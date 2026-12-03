"""查證無意義的文字輸入（太短、只有提問沒有主張）：不送 AI、不耗每日額度、不寫知識庫。"""

MIN_MEANINGFUL_CHARS = 4  # 去掉標點、空白、表情符號後的最少字數
MSG_TOO_SHORT = "內容太短，請貼上完整訊息"

# 只有提問、沒有主張的常見句（已去掉標點與空白後比對）
QUESTION_ONLY_PHRASES = frozenset({
    "這是真的嗎", "是真的嗎", "真的嗎", "是真的假的", "真的假的", "這是真的假的", "是假的嗎", "這是假的嗎",
    "是詐騙嗎", "這是詐騙嗎", "是真是假", "這是真是假", "有人知道嗎", "請問", "請問一下", "幫我查", "幫我查證",
    "幫我查一下", "查證", "求證", "isittrue", "isthisreal", "isthistrue",
})


def is_meaningless_input(text: str) -> bool:
    # str.isalnum 涵蓋中日韓文字、英數；標點、空白、emoji 都是 False
    core = "".join(ch for ch in (text or "") if ch.isalnum()).lower()
    return len(core) < MIN_MEANINGFUL_CHARS or core in QUESTION_ONLY_PHRASES
