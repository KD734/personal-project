"""文本清洗工具"""
import re

# 覆盖常见 emoji / 象形符号区间；不碰中文、英文、标点、箭头以外的正文符号。
_EMOJI_RE = re.compile(
    "["
    "\U0001F000-\U0001F0FF"  # 麻将/纸牌
    "\U0001F1E6-\U0001F1FF"  # 国旗
    "\U0001F300-\U0001FAFF"  # 图形符号、补充符号
    "\U00002600-\U000027BF"  # 杂项符号、装饰符号（✅❌⚠ 都在这里）
    "\U00002B00-\U00002BFF"  # 杂项符号和箭头
    "\U0001F900-\U0001F9FF"
    "\uFE0F\u200D\u20E3"     # 变体选择符 / ZWJ / 键帽
    "]+"
)


def strip_emoji(text: str) -> str:
    """去掉 emoji；保留文字与常规标点"""
    if not text:
        return text
    cleaned = _EMOJI_RE.sub("", text)
    # 去掉 emoji 后残留的多余空格
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned


# markdown 外链：[标题](https://...) / <https://...>
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(\s*(?:https?:)?//[^)\s]+[^)]*\)")
_ANGLE_LINK_RE = re.compile(r"<(https?://[^>\s]+)>")


def strip_external_links(text: str) -> str:
    """把外链降级成纯文本（只动正文，代码块内保持原样）

    模型经常在「参考来源」里编造 CSDN/博客链接，看起来像证据但无法验证。
    这里统一去掉链接语法，保留标题文字。
    """
    if not text or "//" not in text:
        return text

    parts = re.split(r"(```[\s\S]*?```)", text)
    for i in range(0, len(parts), 2):  # 偶数段是代码块之外
        seg = _MD_LINK_RE.sub(r"\1", parts[i])
        seg = _ANGLE_LINK_RE.sub(r"\1", seg)
        parts[i] = seg
    return "".join(parts)
