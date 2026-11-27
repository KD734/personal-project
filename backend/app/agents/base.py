"""智能体基类 — 含对话历史注入"""

import asyncio
import re
import yaml
import os
from abc import ABC, abstractmethod
from config.settings import COURSE_CONFIG_PATH, ACTIVE_COURSE


# 主题归一化：把「给我出几道 for 循环的题」「出5道 for 循环 的题目」都归到 for循环
_TOPIC_NOISE = [
    "给我出", "帮我出", "出几道", "来几道", "做几道", "给我", "帮我",
    "我想", "我要", "能不能", "麻烦", "请", "可以",
    "练习题", "习题", "试题", "考题", "题目", "道题", "几道", "几个",
    "一些", "一下", "关于", "有关", "的", "题",
]
_TOPIC_PUNCT = r"[\s，。！？、,.!?；;：:\"'“”‘’（）()《》<>【】\[\]{}]+"


def normalize_topic(text: str) -> str:
    """把自然语言主题压成可比较的键（用于判断「是不是同一个主题」）"""
    s = (text or "").lower()
    s = re.sub(_TOPIC_PUNCT, "", s)
    s = re.sub(r"\d+道", "", s)
    s = re.sub(r"[一二两三四五六七八九十]+道", "", s)
    for word in _TOPIC_NOISE:
        s = s.replace(word, "")
    # 去掉开头的量词与谓语：「一个爬虫」「讲Python列表」「写个爬虫」
    for _ in range(2):
        s = re.sub(r"^(什么是|介绍一下|讲解一下|解释一下|讲一讲|讲|说|聊|聊聊|出|来|做|写|生成|做一下|帮我|给我|请|麻烦)+", "", s)
        s = re.sub(r"^(一个|这个|那个|几个|个)", "", s)
    return s.strip()


class BaseAgent(ABC):
    """所有智能体的基类"""

    HISTORY_LIMIT = 20  # 默认注入最近20条历史

    def __init__(self, name: str, role_description: str = ""):
        self.name = name
        self.role_description = role_description
        self.prompts = self._load_prompts()

    def _load_prompts(self) -> dict:
        """加载当前课程的 Prompt 模板"""
        prompts_path = os.path.join(COURSE_CONFIG_PATH, ACTIVE_COURSE, "prompts.yaml")
        try:
            with open(prompts_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        except Exception:
            return {}

    def _get_system_prompt(self) -> str:
        """获取当前智能体的系统提示词"""
        return self.prompts.get(self.name, {}).get("system", "")

    def _build_messages(self, system_template: str, user_message: str, **kwargs) -> list[dict]:
        """构建 LLM 消息列表"""
        system_prompt = system_template
        for key, value in kwargs.items():
            system_prompt = system_prompt.replace(f"{{{{{key}}}}}", str(value))
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

    # ================================================================
    # 对话历史注入
    # ================================================================

    def _build_messages_with_history(
        self,
        system_prompt: str,
        user_message: str,
        context: dict = None,
        history_limit: int = None,
    ) -> list[dict]:
        """构建带对话历史的消息列表

        结构: [system_prompt] + [历史消息...] + [user_message]

        Args:
            system_prompt: 系统提示词
            user_message: 当前用户消息
            context: 来自 orchestrator 的 context，含 chat_history
            history_limit: 最多注入多少条历史（默认 HISTORY_LIMIT）
        """
        limit = history_limit or self.HISTORY_LIMIT
        messages = [{"role": "system", "content": system_prompt}]

        # 注入对话历史
        history = (context or {}).get("chat_history", [])
        if history:
            # 取最近N条，且不包含当前消息（以防重复）
            recent = history[-limit:]
            for h in recent:
                # 跳过与当前用户消息相同的内容（去重）
                if h.get("role") == "user" and h.get("content") == user_message:
                    continue
                messages.append({"role": h["role"], "content": h["content"]})

        # 当前用户消息
        messages.append({"role": "user", "content": user_message})

        return messages

    # ================================================================
    # 画像读取（统一按 user_id，避免跨会话取不到画像）
    # ================================================================

    MULTI_VALUE_FIELDS = {
        "known_concepts", "unknown_concepts", "directions", "engagement_topics",
        "preferred_formats", "error_prone_topics", "peak_hours",
    }

    # 数据库 profiles.value 是字符串列，但这几项语义上是数字。
    # 不转的话，agent 里 `cl.get("remember", 0) > 0` 会变成 str > int，直接抛 TypeError。
    NUMERIC_FIELDS = {
        ("cognitive_level", "remember"),
        ("cognitive_level", "understand"),
        ("cognitive_level", "apply"),
        ("cognitive_level", "analyze"),
        ("cognitive_level", "evaluate"),
        ("cognitive_level", "create"),
        ("learning_pace", "avg_session_minutes"),
        ("learning_pace", "streak_days"),
        ("learning_style", "avg_reading_time_ratio"),
    }

    @classmethod
    def _coerce_number(cls, dim: str, field: str, value):
        """把「看起来是数字」的画像字段转成 int/float，其余原样返回"""
        if (dim, field) not in cls.NUMERIC_FIELDS:
            return value
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return value
        try:
            num = float(value)
        except (TypeError, ValueError):
            return value
        return int(num) if num.is_integer() else num

    def _get_profile_summary(self, session_id: str) -> dict:
        """取当前会话所属用户的画像：标量取最新，列表去重累积"""
        from app.db.sqlite_client import db

        row = db.fetch_one("SELECT user_id FROM sessions WHERE id = ?", (session_id,))
        if not row:
            return {}

        rows = db.fetch_all(
            "SELECT dimension, field, value FROM profiles WHERE user_id = ? ORDER BY id ASC",
            (row["user_id"],),
        )
        profile: dict = {}
        for r in rows:
            dim, field, value = r["dimension"], r["field"], r["value"]
            bucket = profile.setdefault(dim, {})
            if field in self.MULTI_VALUE_FIELDS:
                items = bucket.setdefault(field, [])
                for part in self._split_list_value(value):
                    if part and part not in items:
                        items.append(part)
            else:
                bucket[field] = self._coerce_number(dim, field, value)
        return profile

    @staticmethod
    def _split_list_value(value) -> list:
        """历史脏数据兼容：'['XPath', '正则表达式']' 这种整串要拆开"""
        s = str(value or "").strip()
        if s.startswith("[") and s.endswith("]"):
            try:
                import ast
                parts = ast.literal_eval(s)
                if isinstance(parts, (list, tuple)):
                    return [str(p).strip() for p in parts if str(p).strip()]
            except (ValueError, SyntaxError):
                pass
        return [s] if s else []

    # ================================================================
    # 资源复用（避免同一主题重复生成）
    # ================================================================

    def find_reusable_resource(self, session_id: str, res_type: str, topic: str,
                               hours: int = 24):
        """同一会话、同一类型、同一主题，在窗口内已生成过则返回旧资源

        主题按 normalize_topic 归一化后比较：
        「给我出几道 for 循环的题」和「出 5 道 for 循环题目」视为同一主题。
        返回 {"id","title","content"} 或 None。
        """
        from app.db.sqlite_client import db

        target = normalize_topic(topic)
        if not target:
            return None

        try:
            rows = db.fetch_all(
                """SELECT id, title, content, topic FROM resources
                   WHERE session_id = ? AND type = ?
                     AND created_at >= DATE_SUB(NOW(), INTERVAL ? HOUR)
                   ORDER BY id DESC LIMIT 100""",
                (session_id, res_type, hours),
            )
        except Exception as e:
            print(f"[{self.name}] 查询已有资源失败: {e}")
            return None

        for row in rows:
            if normalize_topic(row.get("topic", "")) == target:
                return row
        return None

    def save_assistant_message(self, session_id: str, content: str):
        """把助手回复写入对话历史"""
        from app.db.sqlite_client import db

        try:
            db.execute(
                "INSERT INTO chat_messages (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, "assistant", content),
            )
        except Exception as e:
            print(f"[{self.name}] 保存回复失败: {e}")

    # ================================================================
    # LLM 调用
    # ================================================================

    @abstractmethod
    async def process(self, conn_id: str, session_id: str, message: str, context: dict = None):
        """处理用户消息，通过 SSE 推送结果"""
        pass

    async def _stream_llm(
        self,
        conn_id: str,
        sse_manager,
        messages: list[dict],
        event_type: str = "content",
        max_tokens: int = 4096,
        session_id: str = None,
    ):
        """流式调用 LLM — 每个 chunk 到达立即推送，完成后自动保存到对话历史"""
        from app.core.llm_client import spark_llm

        full_text = ""
        async for chunk in spark_llm.chat_stream(messages, max_tokens=max_tokens):
            if chunk.get("error"):
                await sse_manager.send_event(conn_id, event_type, {
                    "agent": self.name, "type": "error",
                    "chunk": f"\n\n[错误] {chunk['error']}"
                })
                break
            content = chunk.get("content", "")
            if content:
                full_text += content
                await sse_manager.send_event(conn_id, event_type, {
                    "agent": self.name, "type": "text", "chunk": content
                })

        # 自动保存 AI 回复到对话历史
        if full_text and session_id:
            from app.db.sqlite_client import db
            try:
                db.execute(
                    "INSERT INTO chat_messages (session_id, role, content) VALUES (?, ?, ?)",
                    (session_id, "assistant", full_text)
                )
            except Exception as e:
                print(f"[{self.name}] 保存回复失败: {e}")

        return full_text
