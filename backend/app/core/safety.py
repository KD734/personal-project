"""内容安全过滤器 — 防幻觉与敏感内容检测（Phase 1 占位）"""


class SafetyFilter:
    """内容安全过滤"""

    # 敏感词列表（Phase 1 简单实现，后续对接讯飞内容审核API）
    SENSITIVE_WORDS = set()

    @staticmethod
    def check_sensitive(text: str) -> tuple[bool, str]:
        """检查敏感内容，返回 (是否通过, 原因)"""
        # Phase 1: 简单关键词匹配
        for word in SafetyFilter.SENSITIVE_WORDS:
            if word in text:
                return False, f"包含敏感内容: {word}"
        return True, ""

    @staticmethod
    def filter_text(text: str) -> str:
        """过滤文本中的敏感词"""
        result = text
        for word in SafetyFilter.SENSITIVE_WORDS:
            result = result.replace(word, "***")
        return result

    @staticmethod
    def verify_facts(content: str, references: list[str]) -> tuple[bool, str]:
        """事实性校验（Phase 1 占位，后续基于知识库交叉比对）"""
        if not references:
            return True, "无知识库引用，跳过事实校验"
        # Phase 2: 基于 RAG 检索结果交叉比对
        return True, ""


safety_filter = SafetyFilter()
