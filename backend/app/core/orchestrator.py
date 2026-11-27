"""协调智能体 — 意图识别与任务分发 + 对话历史管理"""

import asyncio
import re
import traceback

import numpy as np
from app.core.sse_manager import sse_manager
from app.db.sqlite_client import db


class IntentClassifier:
    """基于 Embedding 语义相似度的意图分类器

    优先用讯飞 Embedding 做语义匹配，不可用时回退到关键词。
    """

    # 意图的自然语言描述（用于 embedding 相似度计算）
    # 描述关键词要尽量区分，避免语义重叠
    INTENT_DESCRIPTIONS = {
        "profile": "自我介绍：我的编程基础是零基础、之前学过Java、我有C语言基础。"
                   "我的学习目标是考试、找工作、做项目。我每天能学1小时。"
                   "我喜欢看视频学习、动手做项目、刷题练习。",
        "learn": "我想学新知识：for循环怎么用、什么是列表推导式、装饰器是什么、"
                 "介绍一下面向对象、Python字典的用法、文件读写怎么操作。"
                 "教我某个知识点、给我讲解某个概念、帮我理解某个技术。",
        "mindmap": "我要思维导图：生成for循环的思维导图、画一个Python基础知识的脑图、"
                   "帮我梳理面向对象的知识结构图、做个知识框架的导图。",
        "practice": "我要做题练习：给我出几道循环的练习题、来一套Python测验题、"
                    "出几道关于列表的考题、考试测试一下。",
        "code": "我要写代码做项目：帮我写一个爬虫、帮我爬取网站数据、"
                "写个爬虫抓取租房价格、做一个计算器项目、开发一个小程序、"
                "给个代码示例看看、编程实现一个功能、帮我实现一个需求、"
                "写个脚本自动处理、帮我开发一个工具。",
        "path": "我要学习路线规划：下一步学什么、帮我规划Python学习路径、"
                "安排一个学习计划、推荐学习顺序。",
        "ask": "我遇到问题求助：为什么代码报错了、这个TypeError怎么改、"
               "程序运行结果不对怎么办、帮我看看这段代码哪里有问题、"
               "这个错误是什么意思。",
        "evaluate": "我要看学习评估报告：评估我的Python水平、我的学习进展怎么样、"
                    "生成一份学习报告、看看我学得如何。",
    }

    # 意图 → 智能体名 映射
    INTENT_AGENT = {
        "profile": "profiler",
        "learn": "content_gen",
        "mindmap": "mindmap_gen",
        "practice": "quiz_gen",
        "code": "code_agent",
        "path": "path_planner",
        "ask": "tutor",
        "evaluate": "content_gen",
    }

    def __init__(self):
        self._intent_embeddings: dict[str, np.ndarray] = {}
        self._initialized = False

    def _ensure_initialized(self):
        """延迟初始化：首次使用时批量计算所有意图描述的 embedding"""
        if self._initialized:
            return
        try:
            from app.rag.embedder import spark_embedder
            for intent, desc in self.INTENT_DESCRIPTIONS.items():
                vec = spark_embedder.embed_query(desc)
                if vec and any(v != 0 for v in vec):
                    self._intent_embeddings[intent] = np.array(vec, dtype=np.float32)
            if self._intent_embeddings:
                print(f"[IntentClassifier] 已初始化 {len(self._intent_embeddings)} 个意图向量")
            else:
                print("[IntentClassifier] 警告：在线 embedding 不可用（意图向量为空），已退化为纯关键词识别")
        except Exception as e:
            print(f"[IntentClassifier] 初始化失败，将使用关键词回退: {e}")
        self._initialized = True

    def classify(self, message: str, min_similarity: float = 0.25) -> tuple[str, float]:
        """返回 (intent, similarity_score)

        若 embedding 不可用或最高相似度低于阈值，返回 ("", 0.0)，由调用方回退关键词。
        """
        self._ensure_initialized()
        if not self._intent_embeddings:
            return ("", 0.0)

        try:
            from app.rag.embedder import spark_embedder
            msg_vec = spark_embedder.embed_query(message)
        except Exception:
            return ("", 0.0)

        if not msg_vec or all(v == 0 for v in msg_vec):
            return ("", 0.0)

        msg_vec = np.array(msg_vec, dtype=np.float32)
        scores = []
        for intent, intent_vec in self._intent_embeddings.items():
            score = self._cosine_similarity(msg_vec, intent_vec)
            scores.append((score, intent))
        scores.sort(reverse=True, key=lambda x: x[0])

        if not scores or scores[0][0] < min_similarity:
            return ("", scores[0][0] if scores else 0.0)

        # 歧义检测：top-2 分数差 < 0.015 时回退关键词，避免误判
        if len(scores) >= 2 and (scores[0][0] - scores[1][0]) < 0.015:
            return ("", scores[0][0])

        return (scores[0][1], scores[0][0])

    @staticmethod
    def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        dot = float(np.dot(a, b))
        norm_a = float(np.linalg.norm(a))
        norm_b = float(np.linalg.norm(b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)


class Orchestrator:
    """协调器：解析用户意图，调度子智能体，管理对话上下文记忆"""

    # 关键词回退（Embedding 不可用或相似度过低时使用）
    INTENT_KEYWORDS = {
        "profile": ["画像", "了解我", "评估一下", "我的水平", "我的基础", "我的情况",
                    "学过", "零基础", "经验", "我学过", "我的目标"],
        "mindmap": ["思维导图", "导图", "脑图", "知识图谱", "结构图"],
        "practice": ["练习", "题目", "做题", "测验", "测试", "考题", "出题", "出几道",
                     "几道", "道题", "刷题"],
        "code": ["编程", "实操", "案例", "写一个", "代码实操", "写代码", "帮我写", "做一个",
                 "代码", "脚本", "程序", "实现"],
        "path": ["路径", "计划", "下一步", "学习路线", "规划", "接下来"],
        "ask": ["为什么", "报错", "错误", "不会", "怎么办", "怎么改"],
        "evaluate": ["评估", "报告", "进展", "学得怎么样", "效果"],
        "learn": ["学习", "教我", "讲解", "什么是", "怎么用", "介绍一下", "了解", "怎么"],
    }

    HISTORY_LIMIT = 20  # 注入LLM的历史消息条数

    def __init__(self):
        self.agents = {}
        self.intent_classifier = IntentClassifier()

    def register_agent(self, name: str, agent):
        """注册子智能体"""
        self.agents[name] = agent

    # 强信号关键词：只要命中就必须匹配该意图，无视 Embedding 结果
    # 注意：不要放模糊词（如"做一个"会被"做一个练习题"触发 → 误判为 code）
    STRONG_KEYWORDS: dict[str, list[str]] = {
        # code — 要求写代码/做项目（全部都指向代码产物）
        "code": ["帮我写", "写一个", "写个", "写段", "写代码",
                 "帮我开发", "爬虫", "代码实操", "编程实现", "写段代码"],
        # mindmap — 可视化脑图
        "mindmap": ["思维导图", "导图", "脑图", "知识图谱"],
        # practice — 做题/测验
        "practice": ["出几道", "出题", "做题", "测验", "练习题", "给我出"],
        # path — 学习规划
        "path": ["学习路线", "学习路径", "学习计划"],
        # evaluate — 评估报告
        "evaluate": ["学得怎么样", "评估报告"],
    }

    # 正则规则：覆盖「出 5 道」「生成一段代码」这类说法变化
    REGEX_RULES = [
        ("practice", re.compile(r"(出|来|给|做)\s*[0-9一二三四五六七八九十]+\s*道")),
        ("practice", re.compile(r"(出|来|给).{0,4}(几|多少)\s*道")),
        ("practice", re.compile(r"(做|练|刷).{0,2}(题|练习)")),
        ("code", re.compile(r"(生成|写|实现|做|开发).{0,8}(代码|脚本|程序|爬虫)")),
        ("mindmap", re.compile(r"(画|做|生成|来).{0,4}(导图|脑图)")),
        ("path", re.compile(r"(下一步|接下来|后面).{0,4}(学|做什么|怎么学)")),
        ("evaluate", re.compile(r"(学习|学得|掌握).{0,4}(报告|评估|怎么样)")),
    ]

    def detect_intent(self, message: str) -> str:
        """意图检测：强信号关键词 → 正则 → Embedding 语义 → 关键词回退 → 默认 ask"""
        # 1) 强信号关键词 — 绝对优先，无视 Embedding
        keyword_intent = self._match_keywords(message, self.STRONG_KEYWORDS)
        if keyword_intent:
            print(f"[Orchestrator] 强信号关键词: {keyword_intent}")
            return keyword_intent

        # 1.5) 正则规则：处理数字/语序变化（如「出 5 道」「生成一段代码」）
        for intent, pattern in self.REGEX_RULES:
            if pattern.search(message):
                print(f"[Orchestrator] 正则匹配: {intent}")
                return intent

        # 2) Embedding 语义匹配
        intent, score = self.intent_classifier.classify(message)
        if intent:
            # 2.5) 反向检查：Embedding 结果是否和弱关键词冲突
            weak_intent = self._match_keywords(message, self.INTENT_KEYWORDS)
            if weak_intent and weak_intent != intent:
                print(f"[Orchestrator] 关键词覆盖 Embedding: {weak_intent} (Embedding 原为 {intent})")
                return weak_intent
            print(f"[Orchestrator] Embedding 匹配: {intent} (相似度 {score:.3f})")
            return intent

        # 3) Embedding 失败 → 回退弱关键词
        weak_intent = self._match_keywords(message, self.INTENT_KEYWORDS)
        if weak_intent:
            return weak_intent

        # 4) 无匹配 → 走 tutor 自然对话
        return "ask"

    @staticmethod
    def _match_keywords(message: str, keyword_map: dict) -> str | None:
        """在 keyword_map 中查找匹配，返回第一个命中的意图"""
        for intent_kw, keywords in keyword_map.items():
            for kw in keywords:
                if kw in message:
                    print(f"[Orchestrator] 关键词匹配: {intent_kw} ← \"{kw}\"")
                    return intent_kw
        return None

    def _count_profile_dimensions(self, session_id: str) -> int:
        """统计当前会话已构建的画像维度数"""
        try:
            row = db.fetch_one("SELECT user_id FROM sessions WHERE id = ?", (session_id,))
            if not row:
                return 0
            rows = db.fetch_all(
                "SELECT COUNT(DISTINCT dimension) as cnt FROM profiles WHERE user_id = ?",
                (row["user_id"],)
            )
            return rows[0]["cnt"] if rows else 0
        except Exception:
            return 0

    # ================================================================
    # 对话历史管理
    # ================================================================

    def save_message(self, session_id: str, role: str, content: str):
        """保存一条消息到对话历史"""
        try:
            db.execute(
                "INSERT INTO chat_messages (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, role, content)
            )
        except Exception as e:
            print(f"[Orchestrator] 保存消息失败: {e}")

    def load_history(self, session_id: str, limit: int = None) -> list[dict]:
        """加载会话的最近N条对话历史"""
        if limit is None:
            limit = self.HISTORY_LIMIT
        try:
            rows = db.fetch_all(
                """SELECT role, content FROM chat_messages
                   WHERE session_id = ?
                   ORDER BY created_at DESC
                   LIMIT ?""",
                (session_id, limit)
            )
            # 反转回时间正序
            rows.reverse()
            return [{"role": r["role"], "content": r["content"]} for r in rows]
        except Exception as e:
            print(f"[Orchestrator] 加载历史失败: {e}")
            return []

    # ================================================================
    # 消息处理
    # ================================================================

    async def handle_message(self, conn_id: str, session_id: str, message: str, context: dict = None):
        """处理用户消息，分发到子智能体（含对话历史注入）

        任何异常都必须以 error + done 收尾：否则前端会永远停在流式状态。
        """
        if context is None:
            context = {}

        intent = ""
        try:
            intent = self.detect_intent(message)

            # 画像冷启动：如果画像维度不足3个，非明确问答的消息优先走 profiler
            if intent not in ("ask", "code", "practice"):
                profile_count = self._count_profile_dimensions(session_id)
                if profile_count < 3:
                    intent = "profile"

            # 1. 保存用户消息
            self.save_message(session_id, "user", message)

            # 2. 加载对话历史，注入 context
            history = self.load_history(session_id)
            context["chat_history"] = history

            # 3. thinking 事件
            await sse_manager.send_event(conn_id, "thinking", {
                "agent": "orchestrator",
                "status": f"正在分析你的需求...（识别意图: {intent}）"
            })

            # 4. 根据意图调度
            agent_name = self.intent_classifier.INTENT_AGENT.get(intent, "content_gen")
            agent = self.agents.get(agent_name)
            if agent:
                await agent.process(conn_id, session_id, message, context)

            # 5. 后台静默画像分析（每5条消息触发一次，不影响用户体验）
            msg_count = self._count_messages(session_id)
            if msg_count % 5 == 0 and msg_count > 0:
                asyncio.create_task(self._background_profile(session_id))

        except Exception as e:
            print(f"[Orchestrator] 处理消息失败: {e}")
            traceback.print_exc()
            try:
                await sse_manager.send_event(conn_id, "content", {
                    "agent": "orchestrator",
                    "type": "error",
                    "chunk": f"\n\n[出错了] {e}\n\n请重试一次。",
                })
            except Exception:
                pass

        finally:
            # 6. done 事件（无论成功失败都发，前端靠它结束流式态）
            try:
                await sse_manager.send_event(conn_id, "done", {
                    "session_id": session_id,
                    "intent": intent,
                    "profile_updated": intent == "profile",
                })
            except Exception:
                pass

    def _count_messages(self, session_id: str) -> int:
        """统计会话消息数"""
        try:
            row = db.fetch_one(
                "SELECT COUNT(*) as cnt FROM chat_messages WHERE session_id = ?",
                (session_id,)
            )
            return row["cnt"] if row else 0
        except Exception:
            return 0

    async def _background_profile(self, session_id: str):
        """后台任务：从最近对话中静默提取画像数据"""
        try:
            from app.agents.profiler import profiler_agent

            # 获取 user_id 和已有画像
            session_row = db.fetch_one("SELECT user_id FROM sessions WHERE id = ?", (session_id,))
            if not session_row:
                return
            user_id = session_row["user_id"]

            existing = db.fetch_all(
                "SELECT dimension, field, value, confidence FROM profiles WHERE user_id = ?",
                (user_id,)
            )
            profile_context = {}
            for row in existing:
                dim = row["dimension"]
                if dim not in profile_context:
                    profile_context[dim] = {}
                profile_context[dim][row["field"]] = row["value"]

            # 加载最近4条对话
            recent = self.load_history(session_id, limit=4)
            if len(recent) < 2:
                return

            # 合并为一段对话文本供提取
            user_msgs = [m["content"] for m in recent if m["role"] == "user"]
            asst_msgs = [m["content"] for m in recent if m["role"] == "assistant"]

            if not user_msgs or not asst_msgs:
                return

            user_text = " ".join(user_msgs[-2:])   # 最近2条用户消息
            asst_text = " ".join(asst_msgs[-2:])    # 最近2条AI回复

            # 调用 profiler 的提取逻辑
            profile_data = await profiler_agent._extract_profile_from_chat(
                user_text, asst_text, profile_context
            )

            if profile_data:
                await profiler_agent._save_profile_data(profile_data, user_id, session_id, None)
                print(f"[Orchestrator] 后台画像更新: {len(profile_data)} 条新数据")

        except Exception as e:
            print(f"[Orchestrator] 后台画像分析失败: {e}")


# 全局协调器
orchestrator = Orchestrator()
