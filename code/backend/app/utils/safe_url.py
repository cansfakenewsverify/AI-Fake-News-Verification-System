"""
SSRF 防護：所有「由使用者或 AI 決定的網址」對外請求都必須經過本模組（spec §9 安全：SSRF）。

- check_url(url)：只允許 http/https、port 80/443；拒絕 localhost、*.local；
  DNS 解析後所有 A/AAAA 位址都不得是 loopback/private/link-local/multicast/reserved。
  被拒 raise BlockedURL（此時保證尚未發出任何 HTTP 請求）。
- safe_get(url, method, timeout=None)：allow_redirects=False 自行跟隨 <=3 次轉址、每跳重檢；
  預設連線逾時 10 s、讀取逾時與牆鐘總時限 CRAWLER_TIMEOUT；回應超過 2 MB 中止（TooLarge）。
  可傳 timeout=(connect, total) 覆寫（url_validator 存活檢查用 (3, 3)）。

牆鐘總時限如何真正守住（urllib3 的 read timeout 是「每次 recv」重新計時，
逐位元組滴流的伺服器可以無限拖延；一次 read(n) 也會阻塞到湊滿 n 或 EOF）：
  1. deadline 在任何 IO 之前建立；DNS 解析（getaddrinfo 本身沒有逾時）在 daemon 執行緒跑，
     主執行緒最多等 min(剩餘時間, DNS_TIMEOUT)；
  2. 連線 + 讀回應標頭也在 daemon 執行緒跑、最多等剩餘時間；每跳 connect / read 逾時取
     min(設定值, 剩餘時間)，較晚開始的轉址跳不會再拿到完整的 10 s + 30 s；
  3. 讀內文期間有看門狗 Timer，到 deadline 就 shutdown 底層 socket 並 close 回應，
     阻塞中的 read 立即返回，一律轉成 FetchTimeout（不會把被截斷的內文當成功）。
  逾時而被放棄的背景執行緒是 daemon，會在自身 socket 逾時後結束，屆時產生的回應會被關閉；
  它只佔一條執行緒，不會讓呼叫端超過總時限。

網址解析（安全審計 V-01，2026-11）：urllib.parse 與 requests 底層的 urllib3 對反斜線等字元的解讀不同，
`http://127.0.0.1:10000\\@example.com/` 會讓 urlparse 看到 example.com、urllib3 卻連到 127.0.0.1:10000。
所以 _parse_strict 拒絕反斜線、空白、控制字元與帳密（user@），用 requests 的正規化結果再以兩個解析器
各解析一次，主機或 port 不一致就拒絕；之後實際送出的是正規化後的那個字串。

DNS rebinding（V-03）：safe_get 連線時直接連到 check_url_target 檢查過的 IP（_pinned_request），
不讓 requests 再解析一次 DNS；Host 標頭、HTTPS 的 SNI 與憑證檢查仍用原本的主機名稱。
單獨呼叫 check_url（例如 analyze API 的預檢）時 DNS 最多等 DNS_TIMEOUT 秒，逾時 raise FetchTimeout。
"""
from __future__ import annotations

import ipaddress
import re
import socket
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, Tuple
from urllib.parse import urljoin, urlparse, urlsplit, urlunsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import parse_url

from app.config import settings

ALLOWED_SCHEMES = ("http", "https")
ALLOWED_PORTS = (80, 443)
CONNECT_TIMEOUT = 10
DNS_TIMEOUT = 10.0
READ_CHUNK = 8192
MAX_BYTES = 2 * 1024 * 1024
MAX_REDIRECTS = 3
REDIRECT_STATUSES = (301, 302, 303, 307, 308)
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}
# 反斜線、空白、控制字元一律拒絕：各解析器對它們的處理不一致，是 SSRF 繞過的主要來源（V-01）
_FORBIDDEN_URL_CHARS = re.compile(r"[\\\s\x00-\x1f\x7f]")


class SafeFetchError(Exception):
    """safe_url 所有錯誤的基底；code 對應 crawler 的 error_code。"""

    code = "http_error"

    def __init__(self, reason: str = ""):
        super().__init__(reason)
        self.reason = reason


class BlockedURL(SafeFetchError):
    """網址被 SSRF 規則拒絕（協定 / port / 主機 / 私網位址 / 轉址到私網）。"""

    code = "blocked_url"


class UnresolvableURL(SafeFetchError):
    """主機名稱 DNS 解析失敗：不是 SSRF，屬一般爬取失敗（不應回 blocked_url）。"""

    code = "http_error"


class FetchTimeout(SafeFetchError):
    code = "timeout"


class TooLarge(SafeFetchError):
    code = "too_large"


class TooManyRedirects(SafeFetchError):
    code = "http_error"


@dataclass(frozen=True)
class CheckedURL:
    """check_url_target 通過後的結果：之後的請求只能用這裡的 url 與 ips，不能再用原始字串。"""

    url: str                 # requests 正規化後、實際會送出的網址
    scheme: str
    host: str
    port: int
    ips: Tuple[str, ...]     # 已檢查過的位址（V-03：連線時固定用這些，不再解析 DNS）


@dataclass
class SafeResponse:
    status_code: int
    url: str
    content: bytes = b""
    headers: Dict[str, str] = field(default_factory=dict)
    encoding: Optional[str] = None

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300

    @property
    def text(self) -> str:
        return self.content.decode(self.encoding or "utf-8", errors="replace")


# ---- 牆鐘時限工具 ----

def _remaining(deadline: float) -> float:
    return max(0.0, deadline - time.monotonic())


def _close_quietly(resp: Any) -> None:
    # _pinned_request 建的 Session 掛在回應上，一起關
    for obj in (resp, getattr(resp, "_owner_session", None)):
        close = getattr(obj, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass


def _abort_response(resp: Any) -> None:
    """從另一條執行緒中斷阻塞中的讀取：先 shutdown 底層 socket，再 close 回應。"""
    raw = getattr(resp, "raw", None)
    for path in (("_fp", "fp", "raw", "_sock"), ("_connection", "sock")):
        obj = raw
        for attr in path:
            obj = getattr(obj, attr, None)
            if obj is None:
                break
        if obj is not None and hasattr(obj, "shutdown"):
            try:
                obj.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            break
    _close_quietly(resp)


def _call_bounded(
    fn: Callable[[], Any],
    timeout: float,
    on_abandoned: Optional[Callable[[Any], None]] = None,
) -> Any:
    """
    在 daemon 執行緒跑 fn，主執行緒最多等 timeout 秒；逾時 raise FetchTimeout。
    fn 的例外原樣拋回。逾時後 fn 才完成時，把結果交給 on_abandoned 收尾（例如關閉回應）。
    """
    if timeout <= 0:
        raise FetchTimeout("total_timeout")
    lock = threading.Lock()
    done = threading.Event()
    box: Dict[str, Any] = {}
    state = {"abandoned": False}

    def run():
        try:
            box["value"] = fn()
        except BaseException as e:  # noqa: BLE001 - 交回主執行緒處理
            box["error"] = e
        with lock:
            done.set()
            abandoned = state["abandoned"]
        if abandoned and on_abandoned is not None and "value" in box:
            try:
                on_abandoned(box["value"])
            except Exception:
                pass

    worker = threading.Thread(target=run, name="safe_url-io", daemon=True)
    worker.start()
    done.wait(timeout)
    with lock:
        if not done.is_set():
            state["abandoned"] = True
            raise FetchTimeout("total_timeout")
    if "error" in box:
        raise box["error"]
    return box["value"]


# ---- SSRF 規則 ----

def _ip_is_forbidden(addr: str) -> bool:
    ip = ipaddress.ip_address(addr.split("%", 1)[0])
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return (
        ip.is_loopback
        or ip.is_private
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    )


def _parse_strict(url: str) -> Tuple[str, str, str, int]:
    """
    回傳 (正規化網址, scheme, host, port)。兩個解析器（urllib／urllib3）看法不一致、
    含反斜線／空白／控制字元、帶帳密 → raise BlockedURL（V-01）。不做任何網路 IO。
    """
    if not isinstance(url, str) or not url.strip():
        raise BlockedURL("empty_url")
    raw = url.strip()
    if _FORBIDDEN_URL_CHARS.search(raw):
        raise BlockedURL("invalid_characters")
    try:
        first_scheme = (urlparse(raw).scheme or "").lower()
    except ValueError:
        raise BlockedURL("invalid_url")
    if first_scheme not in ALLOWED_SCHEMES:
        raise BlockedURL("scheme_not_allowed")
    try:
        prepared = requests.Request("GET", raw).prepare().url   # 與真正送出時同一套正規化
        a, b = parse_url(prepared), urlparse(prepared)           # urllib3 與 urllib 各解析一次
    except Exception:
        raise BlockedURL("invalid_url")
    scheme = (b.scheme or "").lower()
    if scheme not in ALLOWED_SCHEMES or (a.scheme or "").lower() != scheme:
        raise BlockedURL("scheme_not_allowed")
    if a.auth or b.username is not None or b.password is not None or "@" in (b.netloc or ""):
        raise BlockedURL("userinfo_not_allowed")
    host_a = (a.host or "").strip("[]").rstrip(".").lower()
    host_b = (b.hostname or "").rstrip(".").lower()
    if not host_a or not host_b:
        raise BlockedURL("missing_host")
    if host_a != host_b:
        raise BlockedURL("ambiguous_host")
    try:
        port_b = b.port
    except ValueError:
        raise BlockedURL("invalid_port")
    if a.port != port_b:
        raise BlockedURL("ambiguous_port")
    return prepared, scheme, host_a, port_b or (443 if scheme == "https" else 80)


def is_strictly_valid(url: str) -> bool:
    """網址格式是否通過 _parse_strict（不看 port、不解析 DNS）；給 API 的輸入檢查用。"""
    try:
        _parse_strict(url)
    except BlockedURL:
        return False
    return True


def check_url(url: str, dns_timeout: Optional[float] = None) -> None:
    """
    合法回 None；違反 SSRF 規則 raise BlockedURL；DNS 失敗 raise UnresolvableURL。
    DNS 解析最多等 min(dns_timeout, DNS_TIMEOUT) 秒，逾時 raise FetchTimeout。
    """
    check_url_target(url, dns_timeout=dns_timeout)


def check_url_target(url: str, dns_timeout: Optional[float] = None) -> CheckedURL:
    """同 check_url，但回傳 CheckedURL（正規化網址＋檢查過的 IP），safe_get 連線只用它。"""
    prepared, scheme, host, port = _parse_strict(url)
    if port not in ALLOWED_PORTS:
        raise BlockedURL("port_not_allowed")
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise BlockedURL("host_not_allowed")

    wait = DNS_TIMEOUT if dns_timeout is None else min(float(dns_timeout), DNS_TIMEOUT)
    try:
        infos = _call_bounded(
            lambda: socket.getaddrinfo(host, port, type=socket.SOCK_STREAM), wait
        )
    except FetchTimeout:
        raise
    except (socket.gaierror, UnicodeError, OSError) as e:
        raise UnresolvableURL(f"dns_resolution_failed: {e}")
    addrs = {info[4][0] for info in infos}
    if not addrs:
        raise UnresolvableURL("dns_no_address")
    for addr in addrs:
        try:
            forbidden = _ip_is_forbidden(addr)
        except ValueError:
            forbidden = True
        if forbidden:
            raise BlockedURL("private_address")
    # IPv4 優先：雲端主機（Render）不一定有 IPv6 出口；所有位址都已檢查過，連哪一個都安全
    ordered = tuple(sorted(addrs, key=lambda a: (":" in a, a)))
    return CheckedURL(prepared, scheme, host, port, ordered)


class _PinnedHostAdapter(HTTPAdapter):
    """HTTPS 連到固定 IP 時，SNI 與憑證檢查仍以原本的主機名稱為準（憑證對不上就失敗）。"""

    def __init__(self, hostname: str, **kwargs):
        self._hostname = hostname
        super().__init__(**kwargs)

    def init_poolmanager(self, *args, **kwargs):
        kwargs["server_hostname"] = self._hostname
        kwargs["assert_hostname"] = self._hostname
        super().init_poolmanager(*args, **kwargs)


MAX_IPS_TRIED = 3


def _pinned_request(method: str, target: CheckedURL, headers: Dict[str, str], timeout: Any) -> Any:
    """
    V-03：直接連到 check_url_target 檢查過的 IP，不讓 requests 再解析一次 DNS。
    第一個位址連不上（ConnectionError，不含逾時）就改試下一個檢查過的位址，最多 MAX_IPS_TRIED 個。
    """
    last_error: Optional[BaseException] = None
    for ip in target.ips[:MAX_IPS_TRIED]:
        try:
            return _pinned_request_to(method, target, ip, headers, timeout)
        except (requests.exceptions.ConnectTimeout, requests.exceptions.SSLError):
            raise       # 逾時會吃掉牆鐘、憑證錯誤換 IP 也一樣：都不改試
        except requests.exceptions.ConnectionError as e:
            last_error = e
    raise last_error if last_error else SafeFetchError("dns_no_address")


def _pinned_request_to(method: str, target: CheckedURL, ip: str, headers: Dict[str, str], timeout: Any) -> Any:
    parts = urlsplit(target.url)
    ip_host = f"[{ip}]" if ":" in ip else ip
    netloc = ip_host if parts.port is None else f"{ip_host}:{target.port}"
    pinned_url = urlunsplit((parts.scheme, netloc, parts.path or "/", parts.query, ""))
    send_headers = dict(headers)
    send_headers["Host"] = parts.netloc          # 已正規化（punycode、沒有帳密）
    session = requests.Session()
    session.trust_env = False                   # 不吃 HTTP(S)_PROXY 等環境變數
    if parts.scheme == "https":                 # http 不需要 SNI；這兩個參數傳給 http 連線會報錯
        session.mount("https://", _PinnedHostAdapter(target.host))
    try:
        resp = session.request(
            method, pinned_url, headers=send_headers,
            allow_redirects=False, stream=True, timeout=timeout,
        )
    except BaseException:
        session.close()
        raise
    resp._owner_session = session               # _close_quietly 會一起關
    return resp


def _redirect_target(base: str, location: str) -> str:
    """
    轉址目標正規化（照 requests 自己跟隨轉址時的做法）：
    1. requests 把 Location 標頭當 latin-1 解碼；伺服器送的多半是 UTF-8 → 先還原（get_redirect_target 同規則），
       否則中文路徑會被編碼兩次、默默抓錯網址。
    2. 相對網址對 base 展開，再交給 requests 的 prepare：路徑裡的空白、中文百分比編碼，中文網域轉 punycode。
    結果仍會由下一跳的 check_url_target／_parse_strict 完整檢查（反斜線、帳密、私網位址照樣擋）。
    prepare 失敗 → BlockedURL。
    """
    loc = location.strip()
    try:
        loc = loc.encode("latin1").decode("utf8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    joined = urljoin(base, loc)
    try:
        return requests.Request("GET", joined).prepare().url
    except Exception:
        raise BlockedURL("invalid_redirect")


def safe_get(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    max_bytes: int = MAX_BYTES,
    read_body: bool = True,
    timeout: Optional[Tuple[float, float]] = None,
) -> SafeResponse:
    """
    SSRF 安全的 HTTP 請求（同步，async 呼叫端請包 asyncio.to_thread）。
    timeout=(connect, total)：預設 (10, CRAWLER_TIMEOUT)；total 是整次呼叫
    （DNS、所有轉址跳、讀內文）的牆鐘上限，超過一律 raise FetchTimeout。
    read_body=False 時只看狀態碼不讀內文（url_validator 存活檢查用）。
    回傳 SafeResponse（非 2xx 也照常回傳，由呼叫端判斷）；違規 / 逾時 / 過大 raise SafeFetchError 子類。
    """
    if timeout is None:
        connect_limit, total = float(CONNECT_TIMEOUT), float(settings.CRAWLER_TIMEOUT)
    else:
        connect_limit, total = float(timeout[0]), float(timeout[1])
    deadline = time.monotonic() + total
    hdrs = dict(DEFAULT_HEADERS)
    if headers:
        hdrs.update(headers)
    method = method.upper()
    current = url

    for hop in range(MAX_REDIRECTS + 1):
        target = check_url_target(current, dns_timeout=_remaining(deadline))
        remaining = _remaining(deadline)
        if remaining <= 0:
            raise FetchTimeout("total_timeout")
        req_timeout = (min(connect_limit, remaining), min(total, remaining))

        def do_request(t=target, m=method, to=req_timeout):
            # 送出的是檢查過的正規化網址、連到檢查過的 IP（V-01、V-03）
            return _pinned_request(m, t, hdrs, to)

        try:
            # 連線 + 讀回應標頭也受牆鐘限制（逐位元組回標頭的伺服器拖不過 deadline）
            resp = _call_bounded(do_request, _remaining(deadline), on_abandoned=_close_quietly)
        except SafeFetchError:
            raise
        except requests.exceptions.Timeout as e:
            raise FetchTimeout(f"timeout: {e}")
        except requests.exceptions.RequestException as e:
            raise SafeFetchError(f"request_failed: {e}")
        except UnicodeError as e:
            # 轉址 Location 不是合法 UTF-8（例如 /caf\xe9）：requests 在回應階段就 decode 失敗
            raise SafeFetchError(f"invalid_redirect: {e}")

        # 看門狗：到 deadline 強制中斷 socket，讓阻塞中的 read 立刻返回
        aborted = threading.Event()

        def abort(r=resp, flag=aborted):
            flag.set()
            _abort_response(r)

        watchdog = threading.Timer(_remaining(deadline), abort)
        watchdog.daemon = True
        watchdog.start()
        try:
            location = resp.headers.get("Location") if resp.headers else None
            if resp.status_code in REDIRECT_STATUSES and location:
                if hop >= MAX_REDIRECTS:
                    raise TooManyRedirects("too_many_redirects")
                current = _redirect_target(target.url, location)
                if resp.status_code == 303 and method != "HEAD":
                    method = "GET"
                continue

            body = bytearray()
            if method != "HEAD" and read_body:
                declared = resp.headers.get("Content-Length") if resp.headers else None
                if declared and str(declared).isdigit() and int(declared) > max_bytes:
                    raise TooLarge("content_length_over_limit")
                for chunk in resp.iter_content(chunk_size=READ_CHUNK):
                    if aborted.is_set() or time.monotonic() >= deadline:
                        raise FetchTimeout("total_timeout")
                    if not chunk:
                        continue
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        raise TooLarge("body_over_limit")
                # 看門狗 shutdown 後 read 可能回「假 EOF」：內文不完整，視為逾時
                if aborted.is_set():
                    raise FetchTimeout("total_timeout")
            return SafeResponse(
                status_code=resp.status_code,
                url=target.url,
                content=bytes(body),
                headers=dict(resp.headers or {}),
                encoding=getattr(resp, "encoding", None),
            )
        except SafeFetchError:
            raise
        except Exception as e:
            if aborted.is_set():
                raise FetchTimeout("total_timeout")
            if isinstance(e, requests.exceptions.Timeout):
                raise FetchTimeout(f"timeout: {e}")
            if isinstance(e, requests.exceptions.RequestException):
                raise SafeFetchError(f"request_failed: {e}")
            raise
        finally:
            watchdog.cancel()
            _close_quietly(resp)

    raise TooManyRedirects("too_many_redirects")
