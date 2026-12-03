// 安全審計 V-07：vercel.json 的安全標頭。CSP 用雜湊允許 index.html 的內嵌主題 script，
// 改了那段 script 卻忘了更新雜湊，CSP 改成強制模式時首頁會閃白——這個測試把兩者綁在一起。
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const root = new URL("../../", import.meta.url);
const vercel = JSON.parse(readFileSync(new URL("vercel.json", root), "utf8"));
const indexHtml = readFileSync(new URL("index.html", root), "utf8");
const headers = Object.fromEntries(vercel.headers[0].headers.map((h) => [h.key, h.value]));

test("vercel.json sends the security headers on every path", () => {
  assert.equal(vercel.headers[0].source, "/(.*)");
  assert.equal(headers["X-Content-Type-Options"], "nosniff");
  assert.equal(headers["X-Frame-Options"], "DENY");
  assert.ok(headers["Referrer-Policy"]);
  assert.ok(headers["Content-Security-Policy-Report-Only"].includes("frame-ancestors 'none'"));
});

test("CSP script hash matches every inline script in index.html", () => {
  const csp = headers["Content-Security-Policy-Report-Only"];
  const inline = [...indexHtml.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  assert.ok(inline.length >= 1);
  for (const body of inline) {
    const hash = `'sha256-${createHash("sha256").update(body, "utf8").digest("base64")}'`;
    assert.ok(csp.includes(hash), `index.html inline script changed: add ${hash} to script-src in vercel.json`);
  }
});

test("rewrites still proxy /api to Render and keep the SPA fallback", () => {
  assert.deepEqual(vercel.rewrites.map((r) => r.source), ["/api/(.*)", "/((?!assets/)(?!.*\\.[A-Za-z0-9]+$).*)"]);
});

test("SPA fallback skips /assets and file-like paths, and /assets are cached immutably", () => {
  const re = new RegExp(`^${vercel.rewrites[1].source}$`);
  for (const spa of ["/", "/trending", "/r/4c34d3c4-cb78-4a3e-aab2-8d57a4b8e7fe", "/knowledge"]) {
    assert.ok(re.test(spa), `${spa} should fall back to index.html`);
  }
  for (const file of ["/assets/missing-123.js", "/assets/x", "/favicon.svg", "/robots.txt", "/foo/bar.png"]) {
    assert.ok(!re.test(file), `${file} should not be rewritten to index.html`);
  }
  const assetsRule = vercel.headers.find((h) => h.source === "/assets/(.*)");
  assert.ok(assetsRule.headers.some((h) => h.key === "Cache-Control" && h.value.includes("immutable")));
});
