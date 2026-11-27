"""题目生成智能体 — 生成分层练习题（讯飞星火驱动）"""

import json
import uuid
from app.agents.base import BaseAgent
from app.core.sse_manager import sse_manager
from app.db.sqlite_client import db
from app.rag.retriever import retriever


class QuizGenAgent(BaseAgent):
    """练习题生成"""

    def __init__(self):
        super().__init__("quiz_gen", "练习题生成专家")

    async def process(self, conn_id: str, session_id: str, message: str, context: dict = None):
        # 清洗查询词：去掉"给我出几道""练习题"等噪声，提取纯知识点关键词
        raw = message.strip()
        topic = self._clean_topic(raw)

        # 24 小时内同主题已出过题 → 直接复用，避免重复生成
        existing = self.find_reusable_resource(session_id, "quiz", topic)
        if existing:
            print(f"[quiz_gen] 复用已有题目 {existing['id']}")
            try:
                reused = json.loads(existing["content"])
            except Exception:
                reused = None
            if not reused or not self._is_valid_quiz(reused):
                reused = None  # 内容坏了就重新生成
            if reused:
                reused["resource_id"] = existing["id"]
                await sse_manager.send_event(conn_id, "resource_start", {
                    "agent": "quiz_gen", "resource_id": existing["id"], "type": "quiz",
                    "title": existing["title"], "topic": topic,
                })
                await sse_manager.send_event(conn_id, "content", {
                    "agent": "quiz_gen", "type": "text",
                    "chunk": json.dumps(reused, ensure_ascii=False),
                })
                self.save_assistant_message(session_id, f"[生成练习题: {topic}]")
                await sse_manager.send_event(conn_id, "resource_done", {
                    "agent": "quiz_gen", "resource_id": existing["id"], "type": "quiz",
                    "status": "completed",
                })
                return

        profile = self._get_profile_summary(session_id)

        # 根据画像确定题目难度分布
        level = profile.get("knowledge_base", {}).get("level", "入门")
        dist = self._quiz_distribution(level)

        # 加载系统提示与题目模板
        system_template = self._get_system_prompt()
        if not system_template:
            system_template = self._default_system_prompt()

        template_specs = self._load_quiz_templates()
        system_prompt = system_template.replace("{{knowledge_level}}", level)
        system_prompt = system_prompt.replace("{{cognitive_level}}", self._bloom_str(profile))
        system_prompt = system_prompt.replace("{{error_patterns}}", json.dumps(profile.get("error_patterns", {}), ensure_ascii=False))
        system_prompt = system_prompt.replace("{{topic}}", topic)
        system_prompt = system_prompt.replace("{{template_specs}}", self._template_specs_text(template_specs))
        system_prompt = system_prompt.replace("{{count}}", "5")
        system_prompt = system_prompt.replace("{{quiz_distribution}}", dist["desc"])

        # 从习题库检索匹配题目（只查习题，不混教材PPT）
        retrieved = retriever.retrieve_exercises_context(topic, top_k=15)
        if retrieved:
            system_prompt += (
                f"\n\n📚 知识库匹配习题（学生级别: {level}，题目分布: {dist['desc']}）：\n"
                + retrieved
                + "\n\n⚠️ 请直接使用上述题库中的习题！不必自己编题。"
                  "每道题输出时标注来源为题库ID（如「来源: 题库E001」）。"
                  "如果题库中某难度层级的题目不够，再自行补充并标注「来源: 自编」。"
            )
        else:
            system_prompt += (
                "\n\n（知识库中未找到匹配习题，请自行生成。标注「来源: 自编」。）"
            )

        quiz_id = f"res_quiz_{uuid.uuid4().hex[:8]}"

        # 先告知前端即将生成题目
        await sse_manager.send_event(conn_id, "thinking", {
            "agent": "quiz_gen",
            "status": f"正在为「{topic}」生成练习题..."
        })

        messages = self._build_messages_with_history(
            system_prompt,
            f"请为「{topic}」生成5道分层练习题，难度分布: {dist['desc']}。输出标准JSON格式。",
            context
        )

        # ⚠️ 不走流式：静默收集完整响应，避免原始 JSON 显示在聊天中
        from app.core.llm_client import spark_llm
        full_content = ""
        async for chunk in spark_llm.chat_stream(messages, max_tokens=4096):
            if chunk.get("error"):
                await sse_manager.send_event(conn_id, "content", {
                    "agent": "quiz_gen", "type": "error",
                    "chunk": f"\n\n[错误] {chunk['error']}"
                })
                break
            full_content += chunk.get("content", "")

        # 保存 AI 回复到对话历史
        if full_content:
            db.execute(
                "INSERT INTO chat_messages (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, "assistant", f"[生成练习题: {topic}]")
            )

        # 解析 LLM JSON 并转为前端 QuizCard 期望的扁平格式
        raw = self._try_parse_quiz(full_content)
        parsed = self._normalize_quiz(raw, topic, dist)

        # 解析失败兜底：生成默认题目
        if not parsed.get("questions"):
            print(f"[quiz_gen] LLM 输出解析失败，使用默认题目。原始输出(前300字): {full_content[:300]}")
            parsed = self._fallback_quiz(topic)

        # 发送 resource_start → 前端检测到 quiz 类型
        await sse_manager.send_event(conn_id, "resource_start", {
            "agent": "quiz_gen", "resource_id": quiz_id, "type": "quiz",
            "title": f"{topic}分层练习题", "topic": topic,
        })

        # 发送解析后的 JSON 作为内容，前端 QuizCard 直接渲染
        # resource_id 一并带上，前端交卷时才能写回同一条学习记录
        payload = dict(parsed)
        payload["resource_id"] = quiz_id
        payload["topic"] = topic
        await sse_manager.send_event(conn_id, "content", {
            "agent": "quiz_gen", "type": "text",
            "chunk": json.dumps(payload, ensure_ascii=False)
        })

        db.execute(
            """INSERT INTO resources (id, session_id, type, title, topic, content, metadata_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (quiz_id, session_id, "quiz", f"{topic}分层练习题", topic,
             json.dumps(parsed, ensure_ascii=False),
             json.dumps({"difficulty": "分层", "question_count": len(parsed.get("questions", []))}, ensure_ascii=False))
        )

        await sse_manager.send_event(conn_id, "resource_done", {
            "agent": "quiz_gen", "resource_id": quiz_id, "type": "quiz", "status": "completed",
        })

    @staticmethod
    def _clean_topic(message: str) -> str:
        """从用户消息中提取干净的知识点关键词，用于知识库检索"""
        # 去掉常见的噪声词
        noise = ["给我出几道", "给我出", "出几道", "练习题", "题目", "出一道",
                 "来几道", "做一些", "做几道", "出题", "做题", "测验", "的题",
                 "我想", "帮我", "请", "一下", "一些", "几个", "关于"]
        result = message
        for n in sorted(noise, key=len, reverse=True):  # 长的先去掉
            result = result.replace(n, "")
        return result.strip() or message.strip()

    @staticmethod
    def _fallback_quiz(topic: str) -> dict:
        """LLM 解析失败时的默认题目兜底

        options 必须与真实 LLM 输出保持同一结构（[{"key","text"}]），
        否则前端 QuizCard 按 opt.key/opt.text 取值会渲染出空白选项。
        """
        def opts(*pairs):
            return [{"key": k, "text": t} for k, t in pairs]

        return {
            "title": f"{topic} 练习题",
            "questions": [
                {"id": "q1", "type": "single_choice", "level": "basic",
                 "stem": f"下列关于{topic}的描述，正确的是？",
                 "options": opts(("A", "它是 Python 的内置特性"),
                                 ("B", "它只能用于命令行程序"),
                                 ("C", "它必须依赖第三方库"),
                                 ("D", "它不能与其他语法组合")),
                 "answer": "A",
                 "explanation": "本题为兜底题：AI 题目解析失败时给出，用于保证练习流程不中断。"},
                {"id": "q2", "type": "single_choice", "level": "basic",
                 "stem": f"{topic}在编程中的主要作用是？",
                 "options": opts(("A", "提高代码可读性与复用性"),
                                 ("B", "降低程序运行速度"),
                                 ("C", "增加内存占用"),
                                 ("D", "以上都不对")),
                 "answer": "A",
                 "explanation": "兜底题：真实题目请重新生成。"},
                {"id": "q3", "type": "true_false", "level": "basic",
                 "stem": f"{topic}是 Python 编程中的重要概念。",
                 "options": opts(("A", "正确"), ("B", "错误")),
                 "answer": "A",
                 "explanation": "兜底题：真实题目请重新生成。"},
            ],
            "levels": {"basic": {"count": 3}, "intermediate": {"count": 0}, "advanced": {"count": 0}},
        }

    @staticmethod
    def _quiz_distribution(level: str) -> dict:
        """根据学生画像级别确定题目难度分布

        Returns:
            {"desc": "3基础+1进阶+1挑战", "base": 3, "mid": 1, "adv": 1}
        """
        mapping = {
            "零基础": {"desc": "4基础+1进阶", "base": 4, "mid": 1, "adv": 0},
            "入门":   {"desc": "3基础+1进阶+1挑战", "base": 3, "mid": 1, "adv": 1},
            "进阶":   {"desc": "1基础+2进阶+2挑战", "base": 1, "mid": 2, "adv": 2},
            "熟练":   {"desc": "2进阶+3挑战", "base": 0, "mid": 2, "adv": 3},
        }
        return mapping.get(level, {"desc": "3基础+1进阶+1挑战", "base": 3, "mid": 1, "adv": 1})

    @staticmethod
    def _expand_questions(items) -> list:
        """展平 LLM 可能的嵌套：题目对象里又套了一层 questions（有时还是 JSON 字符串）"""
        out = []
        for q in items or []:
            if not isinstance(q, dict):
                continue
            nested = q.get("questions")
            if isinstance(nested, str) and nested.strip().startswith(("[", "{")):
                try:
                    nested = json.loads(nested)
                except Exception:
                    nested = None
            if isinstance(nested, list) and nested:
                out.extend([x for x in nested if isinstance(x, dict)])
                continue
            out.append(q)
        return out

    @staticmethod
    def _is_valid_question(q) -> bool:
        """一道题至少要有题干和 2 个以上选项，否则前端只能渲染出空壳"""
        if not isinstance(q, dict):
            return False
        stem = q.get("stem") or q.get("description") or q.get("question")
        if not (isinstance(stem, str) and stem.strip()):
            return False
        opts = q.get("options")
        if not (isinstance(opts, list) and len(opts) >= 2):
            return False
        return all(isinstance(o, dict) and (o.get("text") or o.get("key")) for o in opts)

    @classmethod
    def _is_valid_quiz(cls, data) -> bool:
        """缓存校验：顶层每题本身就得有题干/选项（嵌套的旧格式不算，直接重新生成）"""
        if not isinstance(data, dict):
            return False
        qs = data.get("questions")
        if not isinstance(qs, list):
            return False
        return any(cls._is_valid_question(q) for q in qs)

    @classmethod
    def _template_specs_text(cls, template_specs: dict) -> str:
        """把模板 JSON 压成几行说明，避免模型照着 JSON 结构往回抄"""
        lines = []
        for spec in (template_specs or {}).get("choice", {}).values():
            if not isinstance(spec, dict):
                continue
            desc = spec.get("description") or spec.get("type") or "题目"
            count = spec.get("option_count", 4)
            lines.append(f"- {desc}（{count} 个选项）")
        return "\n".join(lines) or "- 单选题（4 个选项）\n- 多选题（4 个选项）\n- 判断题（2 个选项）"

    @classmethod
    def _normalize_quiz(cls, raw: dict, title: str, dist: dict) -> dict:
        """将 LLM 输出的任意嵌套 JSON 转为前端 QuizCard 期望的扁平格式"""
        questions = []

        # 如果 LLM 输出扁平 questions 数组且有内容，直接用
        if "questions" in raw and isinstance(raw["questions"], list) and len(raw["questions"]) > 0:
            questions = raw["questions"]
        else:
            # questions 为空或不存在 → 尝试从嵌套结构提取
            # 尝试从嵌套结构中提取
            def _ensure_id(q, i):
                if isinstance(q, dict) and not q.get("id"):
                    q["id"] = f"q{i + 1}"
                return q

            def _extract(obj: dict, default_type: str, stem_keys: tuple):
                """从嵌套对象中提取题目，stem_keys 是备选的 stem 来源字段"""
                for q in obj:
                    if isinstance(q, dict):
                        q.setdefault("type", default_type)
                        # 尝试多个字段填充 stem
                        if not q.get("stem"):
                            for key in stem_keys:
                                if q.get(key):
                                    q["stem"] = q.pop(key)
                                    break
                        # 最后回退：用 description 或 question
                        if not q.get("stem"):
                            q["stem"] = q.get("description", q.get("question", ""))
                        _ensure_id(q, len(questions))
                        questions.append(q)

            # 选择题
            choice = raw.get("choice", {})
            for key, qtype in [("single_choice", "single_choice"),
                               ("multi_choice", "multi_choice"),
                               ("true_false", "true_false")]:
                arr = choice.get(key, [])
                _extract(arr if isinstance(arr, list) else [arr], qtype, ("stem",))

            # 编程题（只在有内容时提取）
            code = raw.get("code", {})
            if isinstance(code, dict):
                code_arr = [code.get("structure", code)]
            else:
                code_arr = code if isinstance(code, list) else []
            code_arr = [c for c in code_arr if isinstance(c, dict) and (c.get("stem") or c.get("description"))]
            _extract(code_arr, "code", ("description", "stem", "title"))

            # 开放题（只在有内容时提取）
            open_d = raw.get("open", {})
            if isinstance(open_d, dict):
                open_arr = [open_d.get("structure", open_d)]
            else:
                open_arr = open_d if isinstance(open_d, list) else []
            for o in open_arr:
                if isinstance(o, dict) and (o.get("stem") or o.get("scenario") or o.get("description") or o.get("tasks")):
                    o.setdefault("type", "open")
                    if not o.get("stem"):
                        parts = [o.get("scenario", o.get("description", ""))]
                        for t in o.get("tasks", []):
                            parts.append(f"• {t}")
                        o["stem"] = "\n".join(filter(None, parts))
                    _ensure_id(o, len(questions))
                    questions.append(o)

        # 展平 + 校验：把「模板结构」直接抄回来的空壳题丢掉，
        # 只保留有题干、有选项的真题。
        cleaned = []
        for q in cls._expand_questions(questions):
            if not cls._is_valid_question(q):
                continue
            q.setdefault("type", "single_choice")
            q.setdefault("level", "basic")
            if not q.get("stem"):
                q["stem"] = q.get("description") or q.get("question") or ""
            q.setdefault("id", f"q{len(cleaned) + 1}")
            if not q.get("answer") and q.get("answers"):
                q["answer"] = q["answers"][0]
            cleaned.append(q)

        return {
            "title": f"{title} 分层练习题",
            "questions": cleaned[:5],
            "levels": {
                "basic": {"count": dist["base"]},
                "intermediate": {"count": dist["mid"]},
                "advanced": {"count": dist["adv"]},
            },
        }

    def generate_sync(self, session_id: str, topic: str, question_count: int = 5) -> dict:
        """同步生成练习题（不走 SSE，供 REST API 调用）

        Returns:
            QuizCard 兼容的 dict: {"title":"...", "questions":[...], "levels":{...}}
        """
        existing = self.find_reusable_resource(session_id, "quiz", topic)
        if existing:
            try:
                data = json.loads(existing["content"])
                if self._is_valid_quiz(data):
                    data["resource_id"] = existing["id"]
                    print(f"[quiz_gen] 复用已有题目 {existing['id']}")
                    return data
                print(f"[quiz_gen] 缓存题目无有效题干/选项，忽略并重新生成: {existing['id']}")
            except Exception as e:
                print(f"[quiz_gen] 旧题目解析失败，重新生成: {e}")

        profile = self._get_profile_summary(session_id)
        level = profile.get("knowledge_base", {}).get("level", "入门")
        dist = self._quiz_distribution(level)

        system_template = self._get_system_prompt()
        if not system_template:
            system_template = self._default_system_prompt()

        template_specs = self._load_quiz_templates()
        system_prompt = system_template.replace("{{knowledge_level}}", level)
        system_prompt = system_prompt.replace("{{cognitive_level}}", self._bloom_str(profile))
        system_prompt = system_prompt.replace("{{error_patterns}}", json.dumps(profile.get("error_patterns", {}), ensure_ascii=False))
        system_prompt = system_prompt.replace("{{topic}}", topic)
        system_prompt = system_prompt.replace("{{template_specs}}", self._template_specs_text(template_specs))
        system_prompt = system_prompt.replace("{{count}}", str(question_count))
        system_prompt = system_prompt.replace("{{quiz_distribution}}", dist["desc"])

        # 从习题库检索
        retrieved = retriever.retrieve_exercises_context(topic, top_k=15)
        if retrieved:
            system_prompt += (
                f"\n\n📚 知识库匹配习题（学生级别: {level}，题目分布: {dist['desc']}）：\n"
                + retrieved
                + "\n\n⚠️ 请直接使用上述题库中的习题！不必自己编题。"
                  "每道题输出时标注来源为题库ID（如「来源: 题库E001」）。"
                  "如果题库中某难度层级的题目不够，再自行补充并标注「来源: 自编」。"
            )
        else:
            system_prompt += "\n\n（知识库中未找到匹配习题，请自行生成。标注「来源: 自编」。）"

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": (
                f"请为「{topic}」生成{question_count}道分层练习题，难度分布: {dist['desc']}。"
                "⚠️ 只出选择题（单选+多选）和判断题，不要出编程题和开放题。输出标准JSON格式。"
            )},
        ]

        import traceback as _tb
        import uuid as _uuid

        # 调用 LLM 生成
        try:
            from app.core.llm_client import spark_llm
            raw_text = spark_llm.chat_sync(messages, max_tokens=4096)
        except Exception as e:
            print(f"[quiz_gen] LLM调用失败: {e}")
            _tb.print_exc()
            raise RuntimeError(f"AI服务调用失败: {str(e)[:100]}") from e

        # 解析 LLM 输出
        try:
            raw = self._try_parse_quiz(raw_text)
            parsed = self._normalize_quiz(raw, topic, dist)
        except Exception as e:
            print(f"[quiz_gen] 题目解析失败: {e}")
            print(f"[quiz_gen] LLM原始输出(前500字): {raw_text[:500]}")
            _tb.print_exc()
            raise RuntimeError(f"题目解析失败: {str(e)[:100]}") from e

        if not parsed.get("questions"):
            print(f"[quiz_gen] LLM未生成有效题目，原始输出(前500字): {raw_text[:500]}")
            raise RuntimeError("AI未能生成有效题目，请重试")

        # 保存到 resources 表（不阻塞主流程）
        quiz_id = f"res_quiz_{_uuid.uuid4().hex[:8]}"
        try:
            db.execute(
                """INSERT INTO resources (id, session_id, type, title, topic, content, metadata_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (quiz_id, session_id, "quiz", f"{topic}分层练习题", topic,
                 json.dumps(parsed, ensure_ascii=False),
                 json.dumps({"difficulty": "分层", "question_count": len(parsed.get("questions", []))}, ensure_ascii=False))
            )
        except Exception as e:
            print(f"[quiz_gen] 保存练习失败（不影响使用）: {e}")

        parsed["resource_id"] = quiz_id
        return parsed

    def _bloom_str(self, profile: dict) -> str:
        cl = profile.get("cognitive_level", {})
        try:
            remember = float(cl.get("remember", 0) or 0)
        except (TypeError, ValueError):
            remember = 0
        if isinstance(cl, dict) and remember > 0:
            return ", ".join(f"{k}={v}" for k, v in cl.items())
        return "默认入门"

    def _load_quiz_templates(self) -> dict:
        import os, yaml
        from config.settings import COURSE_CONFIG_PATH, ACTIVE_COURSE
        path = os.path.join(COURSE_CONFIG_PATH, ACTIVE_COURSE, "quiz_templates.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _try_parse_quiz(self, text: str) -> dict:
        """从LLM输出中提取JSON，支持裸JSON和```json代码块包裹"""
        import re

        content = text.strip()

        # 策略1: 去掉 ```json ... ``` 代码块包裹
        m = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', content, re.DOTALL)
        if m:
            content = m.group(1).strip()

        # 策略2: 括号计数找最外层 {"..."questions"...} 对象
        try:
            return self._brace_parse_json(content)
        except ValueError:
            pass

        # 策略3: 正则兜底（非贪婪）
        match = re.search(r'\{[\s\S]*?"questions"[\s\S]*?\}', content)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass

        return {"raw": text, "questions": []}

    @staticmethod
    def _brace_parse_json(text: str) -> dict:
        """括号计数找第一个完整JSON对象（含 "questions" 键）"""
        start = text.find('{')
        if start == -1:
            raise ValueError("no brace")

        depth = 0
        in_string = False
        escape = False
        for i in range(start, len(text)):
            ch = text[i]
            if escape:
                escape = False
                continue
            if ch == '\\':
                escape = True
                continue
            if ch == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    candidate = text[start:i + 1]
                    parsed = json.loads(candidate)
                    # 接受 questions / choice / code / open 任意格式
                    if any(k in parsed for k in ("questions", "choice", "code", "open")):
                        return parsed
        raise ValueError("no matching close brace")

    def _default_system_prompt(self) -> str:
        return """你是Python练习题专家。基于学生画像生成分层练习题。
- 基础层(40%): 巩固概念，选择题+判断题
- 进阶层(40%): 编程实操，编程题
- 挑战层(20%): 开放思考题
⚠️ 优先使用知识库中的习题，标注来源。知识库不足时再自行补充。
输出标准JSON格式：{"title":"...","questions":[{...}]}"""


quiz_gen_agent = QuizGenAgent()
