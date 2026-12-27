"""文本类小工具：Base64 编解码 + 七种大小写转换。

对应站点 /document/base/（Convert Base64 Online）和 /document/case/（Convert Case Online）。
两页都是纯文本处理，站点把内容 POST 到服务器再回来（引擎码 80032/80033），这里也放在服务端做，
好处是解码时的编码判定和错误提示只写一份，浏览器端不用重复实现。
"""
from __future__ import annotations

import base64
import binascii
import re

# 站点 case 页上的 7 个按钮，顺序一致
CASE_MODES = [
    ("sentence", "Sentence Case", "句首大写"),
    ("upper", "Upper Case", "全大写"),
    ("lower", "Lower Case", "全小写"),
    ("capitalized", "Capitalized Case", "每词首字母大写"),
    ("title", "Title Case", "标题式（虚词小写）"),
    ("alternating", "Alternating Case", "大小写交替"),
    ("inverse", "Inverse Case", "大小写互换"),
]

# Title Case 里保持小写的虚词（站点没给规则，按英文排版惯例）
MINOR_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into",
    "nor", "of", "on", "onto", "or", "over", "per", "the", "to", "up", "via",
    "with", "vs", "vs.",
}


# ---------------- Base64 ----------------

_PURE_B64 = re.compile(r"^[A-Za-z0-9+/=_\- \t\r\n]+$")


def base64_encode(text: str) -> str:
    """文本（UTF-8）→ Base64，按 76 字符换行，和站点输出一致。"""
    raw = text.encode("utf-8")
    enc = base64.b64encode(raw).decode("ascii")
    return "\n".join(enc[i:i + 76] for i in range(0, len(enc), 76))


def base64_decode(text: str) -> str:
    """Base64 → 文本。容忍换行/空格、缺 padding、URL-safe 变体。"""
    compact = re.sub(r"\s+", "", text or "")
    if not compact:
        return ""
    if not _PURE_B64.match(text):
        bad = sorted({c for c in compact if not re.match(r"[A-Za-z0-9+/=_-]", c)})[:6]
        raise ValueError(f"不是合法的 Base64：出现 {''.join(bad)!r} 这类字符")
    compact = compact.replace("-", "+").replace("_", "/").rstrip("=")
    compact += "=" * (-len(compact) % 4)
    try:
        raw = base64.b64decode(compact, validate=True)
    except (binascii.Error, ValueError) as e:
        raise ValueError(f"Base64 长度或字符有误（{e}）") from e
    # 依次尝试常见编码，都失败就按 latin-1 兜底，保证一定出文本
    for enc in ("utf-8", "gb18030", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


# ---------------- 大小写 ----------------

def _sentence(text: str) -> str:
    """每句首字母大写、其余小写。句界：。！？.!? + 换行。"""
    out = []
    start_of_sentence = True
    for ch in text.lower():
        if start_of_sentence and ch.isalpha():
            out.append(ch.upper())
            start_of_sentence = False
        else:
            out.append(ch)
            if ch in ".!?。！？\n":
                start_of_sentence = True
    return "".join(out)


def _capitalized(text: str) -> str:
    """每个词首字母大写、其余小写（对所有语言都先把字转小写再抬首字母）。"""
    return re.sub(r"\S+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), text)


def _title(text: str) -> str:
    """标题式：首尾词一定大写，中间的虚词（a/an/the/of/in…）保持小写。"""
    parts = re.split(r"(\s+)", text)
    idx = [i for i, p in enumerate(parts) if p and not p.isspace()]
    for n, i in enumerate(idx):
        w = parts[i].lower()
        bare = re.sub(r"^[^\w]+|[^\w]+$", "", w)
        middle = 0 < n < len(idx) - 1
        if bare and not (middle and bare in MINOR_WORDS):
            j = next((k for k, c in enumerate(w) if c.isalpha()), None)
            if j is not None:
                w = w[:j] + w[j].upper() + w[j + 1:]
        parts[i] = w
    return "".join(parts)


def _alternating(text: str) -> str:
    """字母大小写交替，非字母字符不参与计数（aBcD…）。"""
    out = []
    upper = False
    for ch in text:
        if ch.isalpha():
            out.append(ch.upper() if upper else ch.lower())
            upper = not upper
        else:
            out.append(ch)
    return "".join(out)


def _inverse(text: str) -> str:
    return text.swapcase()


_IMPL = {
    "sentence": _sentence,
    "upper": str.upper,
    "lower": str.lower,
    "capitalized": _capitalized,
    "title": _title,
    "alternating": _alternating,
    "inverse": _inverse,
}


def convert_case(text: str, mode: str) -> str:
    fn = _IMPL.get((mode or "").lower())
    if not fn:
        raise ValueError(f"未知的大小写方式 {mode!r}，可选：{' '.join(m for m, _, _ in CASE_MODES)}")
    return fn(text or "")
