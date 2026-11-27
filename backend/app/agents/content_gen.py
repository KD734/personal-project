"""内容生成智能体 — 生成课程讲解文档、思维导图、拓展阅读（讯飞星火驱动）"""

import json
import uuid
from app.agents.base import BaseAgent
from app.core.sse_manager import sse_manager
from app.db.sqlite_client import db
from app.rag.retriever import retriever


class ContentGenAgent(BaseAgent):
    """课程内容生成 — 完整输出"""

    def __init__(self):
        super().__init__("content_gen", "课程内容生成专家")

    async def process(self, conn_id: str, session_id: str, message: str, context: dict = None):
        # 直接用用户原始消息作为主题，让 LLM 自行理解，不靠硬编码关键词
        topic = message.strip()

        # 24 小时内同一主题已生成过 → 直接复用，避免重复生成、重复入库
        existing = self.find_reusable_resource(session_id, "document", topic)
        if existing:
            print(f"[content_gen] 复用已有资源 {existing['id']}")
            await sse_manager.send_event(conn_id, "resource_start", {
                "agent": self.name, "resource_id": existing["id"], "type": "document",
                "title": existing["title"], "topic": topic,
            })
            await sse_manager.send_event(conn_id, "content", {
                "agent": self.name, "type": "text", "chunk": existing["content"] or "",
            })
            self.save_assistant_message(session_id, existing["content"] or "")
            await sse_manager.send_event(conn_id, "resource_done", {
                "agent": self.name, "resource_id": existing["id"], "type": "document",
                "status": "completed",
            })
            return

        profile = self._get_profile_summary(session_id)
        level = profile.get("knowledge_base", {}).get("level", "入门")

        system_template = self._get_system_prompt()
        if not system_template:
            system_template = self._default_system_prompt()

        system_prompt = system_template.replace("{{knowledge_level}}", level)
        system_prompt = system_prompt.replace("{{learning_style}}", profile.get("learning_style", {}).get("type", "未知"))
        system_prompt = system_prompt.replace("{{error_patterns}}", json.dumps(profile.get("error_patterns", {}), ensure_ascii=False))
        system_prompt = system_prompt.replace("{{cognitive_level}}", self._bloom_str(profile))
        system_prompt = system_prompt.replace("{{topic}}", topic)
        system_prompt = system_prompt.replace("{{topic_context}}", f"Python程序设计 - {topic}")
        retrieved = retriever.retrieve_context(topic, profile)
        system_prompt = system_prompt.replace("{{retrieved_chunks}}",
            retrieved if retrieved else "（暂无相关知识库数据）")
        system_prompt = system_prompt.replace("{{avg_session_minutes}}", str(profile.get("learning_pace", {}).get("avg_session_minutes", 30)))

        doc_id = f"res_doc_{uuid.uuid4().hex[:8]}"
        # 资源标题取前20字做缩略名
        short_title = topic[:20] + ("…" if len(topic) > 20 else "")

        await sse_manager.send_event(conn_id, "resource_start", {
            "agent": "content_gen", "resource_id": doc_id, "type": "document",
            "title": f"{short_title} - 学习文档", "topic": topic,
        })

        messages = self._build_messages_with_history(
            system_prompt,
            f"用户想了解：{topic}\n请根据用户的需求生成一份完整的学习文档。",
            context
        )

        full_content = await self._stream_llm(
            conn_id, sse_manager, messages, event_type="content", session_id=session_id
        )

        db.execute(
            """INSERT INTO resources (id, session_id, type, title, topic, content, metadata_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (doc_id, session_id, "document", f"{short_title} - 学习文档", topic, full_content,
             json.dumps({"difficulty": level, "estimated_minutes": 15, "word_count": len(full_content)}, ensure_ascii=False))
        )

        await sse_manager.send_event(conn_id, "resource_done", {
            "agent": "content_gen", "resource_id": doc_id, "type": "document", "status": "completed",
        })

    def _bloom_str(self, profile: dict) -> str:
        cl = profile.get("cognitive_level", {})
        try:
            remember = float(cl.get("remember", 0) or 0)
        except (TypeError, ValueError):
            remember = 0
        if isinstance(cl, dict) and remember > 0:
            return ", ".join(f"{k}={v}" for k, v in cl.items())
        return "入门"

    def _default_system_prompt(self) -> str:
        return """你是Python课程内容生成专家。基于学生画像生成个性化讲解文档。
输出标准Markdown格式，包含概念讲解、代码示例、易错点提醒和总结。"""


class MindmapAgent(BaseAgent):
    """思维导图生成"""

    def __init__(self):
        super().__init__("mindmap_gen", "知识可视化专家")

    async def process(self, conn_id: str, session_id: str, message: str, context: dict = None):
        topic = message.replace("思维导图", "").replace("导图", "").strip() or "Python基础"

        existing = self.find_reusable_resource(session_id, "mindmap", topic)
        if existing:
            print(f"[mindmap] 复用已有资源 {existing['id']}")
            await sse_manager.send_event(conn_id, "resource_start", {
                "agent": "mindmap_gen", "resource_id": existing["id"], "type": "mindmap",
                "title": existing["title"], "topic": topic,
            })
            await sse_manager.send_event(conn_id, "content", {
                "agent": "mindmap_gen", "type": "text", "chunk": existing["content"] or "",
            })
            self.save_assistant_message(session_id, existing["content"] or "")
            await sse_manager.send_event(conn_id, "resource_done", {
                "agent": "mindmap_gen", "resource_id": existing["id"], "type": "mindmap",
                "status": "completed",
            })
            return

        mm_id = f"res_mm_{uuid.uuid4().hex[:8]}"
        await sse_manager.send_event(conn_id, "resource_start", {
            "agent": "mindmap_gen", "resource_id": mm_id, "type": "mindmap",
            "title": f"{topic}思维导图", "topic": topic,
        })

        system_prompt = """你是知识可视化专家。生成Mermaid mindmap格式的思维导图。
要求：以主题为中心，展开3-4层分支（概念、语法、示例、注意），每个节点简洁（10字以内）。
只输出 ```mermaid ... ``` 代码块，不要其他文字。"""

        messages = self._build_messages_with_history(
            system_prompt,
            f"主题：{topic}",
            context
        )

        full_content = await self._stream_llm(
            conn_id, sse_manager, messages, event_type="content", session_id=session_id
        )

        db.execute(
            """INSERT INTO resources (id, session_id, type, title, topic, content, metadata_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (mm_id, session_id, "mindmap", f"{topic}思维导图", topic, full_content,
             json.dumps({"format": "mermaid"}, ensure_ascii=False))
        )

        await sse_manager.send_event(conn_id, "resource_done", {
            "agent": "mindmap_gen", "resource_id": mm_id, "type": "mindmap", "status": "completed",
        })


class ReadingAgent(BaseAgent):
    """拓展阅读"""

    def __init__(self):
        super().__init__("reading_gen", "拓展阅读生成专家")

    async def process(self, conn_id: str, session_id: str, message: str, context: dict = None):
        topic = message.replace("阅读", "").replace("拓展", "").strip() or "Python进阶"
        rid = f"res_rd_{uuid.uuid4().hex[:8]}"

        await sse_manager.send_event(conn_id, "resource_start", {
            "agent": "reading_gen", "resource_id": rid, "type": "reading",
            "title": f"{topic}拓展阅读", "topic": topic,
        })

        system_prompt = "推荐3个Python学习资源（书籍/网站/项目），每个简要说明。输出Markdown格式，含链接。"

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"{topic}"},
        ]

        full_content = await self._stream_llm(conn_id, sse_manager, messages, event_type="content")

        db.execute(
            """INSERT INTO resources (id, session_id, type, title, topic, content, metadata_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (rid, session_id, "reading", f"{topic}拓展阅读", topic, full_content,
             json.dumps({"format": "markdown"}, ensure_ascii=False))
        )

        await sse_manager.send_event(conn_id, "resource_done", {
            "agent": "reading_gen", "resource_id": rid, "type": "reading", "status": "completed",
        })


content_gen_agent = ContentGenAgent()
mindmap_agent = MindmapAgent()
reading_agent = ReadingAgent()
