"""学习路径 API — 基于 trea 知识库 + 学生画像的个性化路径"""

import json
import os
import uuid
from fastapi import APIRouter, HTTPException
from app.db.sqlite_client import db
from app.models.learning_path import (
    LearningPathResponse, RecommendationsResponse,
    RecommendationItem, CompleteTopicRequest,
    StartPracticeRequest, SubmitPracticeRequest,
)
from config.settings import KNOWLEDGE_DATA_DIR

router = APIRouter(prefix="/api", tags=["学习路径"])

# ── 兴趣方向 → trea 路径映射 ──
# 画像里存的是中文标签（问卷映射后的值），这里必须用中文 key
INTEREST_TO_PATHS = {
    "数据分析/AI": ["path_3", "path_4"],
    "数据分析": ["path_3", "path_4"],
    "AI": ["path_4"],
    "Web开发": ["path_2"],
    "Web 开发": ["path_2"],
    "爬虫": ["path_2"],
    "游戏开发": ["path_4"],
    "自动化脚本": ["path_2"],
    "算法": ["path_4"],
}

# ── 编程基础 → 起点策略 ──
LEVEL_STRATEGY = {
    "零基础":    {"mode": "full",    "desc": "从零开始", "unlock_count": 1},
    "了解一点":  {"mode": "fast",    "desc": "快速过基础", "unlock_count": 4},
    "入门":      {"mode": "fast",    "desc": "快速过基础", "unlock_count": 4},
    "有一点基础": {"mode": "fast",    "desc": "快速过基础", "unlock_count": 4},
    "有基础":    {"mode": "fast",    "desc": "快速过基础", "unlock_count": 6},
    "进阶":      {"mode": "fast",    "desc": "快速过基础", "unlock_count": 6},
    "比较熟练":  {"mode": "skip",    "desc": "直接进入方向", "unlock_count": 99},
    "熟练":      {"mode": "skip",    "desc": "直接进入方向", "unlock_count": 99},
}


def _norm_text(s: str) -> str:
    """去掉空格和常见标点，便于主题名/知识点匹配"""
    if not s:
        return ""
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


def _topic_is_known(topic_title: str, known_concepts: set[str]) -> bool:
    """主题名与画像 known_concepts 是否命中（相等或互相包含）"""
    t = _norm_text(topic_title)
    if not t:
        return False
    for c in known_concepts:
        n = _norm_text(c)
        if not n:
            continue
        if t == n or (len(t) >= 4 and t in n) or (len(n) >= 4 and n in t):
            return True
    return False


LEGACY_PHASE_TITLE = "已学过的内容"


def _apply_sequential_status(phases: list) -> None:
    """严格顺序解锁：整条主线同时只有一个 available 主题

    - 已完成的保持 completed
    - 第一个未完成的主题 → available，其余全部 locked
    - 阶段：全部完成 → completed；含当前 available → available；否则 locked
    - 「已学过的内容」是存档，不参与主线
    """
    flow = []
    for phase in phases:
        if phase.get("title") == LEGACY_PHASE_TITLE:
            continue
        flow.extend(phase.get("topics", []))

    first_open = None
    for t in flow:
        if t.get("status") != "completed":
            first_open = t
            break

    for t in flow:
        if t.get("status") != "completed":
            t["status"] = "available" if t is first_open else "locked"

    for phase in phases:
        topics = phase.get("topics", [])
        total = len(topics)
        done = sum(1 for t in topics if t.get("status") == "completed")
        phase["progress"] = round(done / total, 2) if total else 0

        if phase.get("title") == LEGACY_PHASE_TITLE:
            phase["status"] = "completed" if total and done == total else "locked"
        elif total and done == total:
            phase["status"] = "completed"
        elif any(t.get("status") == "available" for t in topics):
            phase["status"] = "available"
        else:
            phase["status"] = "locked"


def _load_trea_data() -> list[dict]:
    """加载 trea 学习路径数据"""
    path_file = os.path.join(KNOWLEDGE_DATA_DIR, "learning_paths.json")
    try:
        with open(path_file, "r", encoding="utf-8") as f:
            return json.load(f).get("learning_paths", [])
    except Exception:
        return []


def _get_user_profile(user_id: str) -> dict:
    """读取用户画像，转为扁平 dict"""
    rows = db.fetch_all(
        "SELECT dimension, field, value FROM profiles WHERE user_id = ?", (user_id,)
    )
    p = {}
    for r in rows:
        p.setdefault(r["dimension"], {})[r["field"]] = r["value"]
    return p


def _normalize_level(level: str) -> str:
    """把画像里的等级归一到策略表的键"""
    if not level:
        return "零基础"
    if level in LEVEL_STRATEGY:
        return level
    aliases = {
        "新手": "零基础", "零基础起步": "零基础",
        "了解过": "了解一点", "了解": "了解一点",
        "有经验": "有基础", "有编程基础": "有基础",
        "进阶": "进阶", "熟练": "比较熟练",
    }
    return aliases.get(level, "零基础")


def _interest_tags(raw) -> list[str]:
    """画像里的 directions 可能是字符串、列表字符串（"['数据分析', 'AI']"）或多值"""
    s = str(raw or "").strip()
    if s.startswith("[") and s.endswith("]"):
        try:
            import ast
            arr = ast.literal_eval(s)
            if isinstance(arr, (list, tuple)):
                return [str(x).strip() for x in arr if str(x).strip()]
        except (ValueError, SyntaxError):
            pass
    return [s] if s else []


def _normalize_interest(raw) -> str:
    """兼容历史英文 key、列表字符串与中文标签，返回一个可映射的兴趣"""
    en_to_cn = {
        "data_ai": "数据分析/AI", "web": "Web开发", "game": "游戏开发",
        "automation": "自动化脚本", "algorithm": "算法",
    }
    for item in _interest_tags(raw):
        tag = en_to_cn.get(item, item)
        if tag in INTEREST_TO_PATHS:
            return tag
    tags = _interest_tags(raw)
    return tags[0] if tags else ""


def _build_personalized_phases(session_id: str) -> dict:
    """根据学生画像生成个性化学习路径 phases

    规则：
    - 只用 config 里 4 条路径，不凭空生成主题
    - 零基础/入门等先走「入门阶段」，比较熟练直接从兴趣方向开始
    - 画像里 known_concepts 命中的主题直接标 completed，不重复学
    - 推荐下一步取第一个未完成的 available 主题
    """
    # 1. 查用户
    session = db.fetch_one("SELECT user_id FROM sessions WHERE id = ?", (session_id,))
    user_id = session["user_id"] if session else None
    if not user_id:
        return {"phases": [], "recommended_next": {}}

    # 2. 读画像（等级 / 兴趣 / 已知知识点）
    profile = _get_user_profile(user_id)
    level_raw = profile.get("knowledge_base", {}).get("level", "零基础")
    level = _normalize_level(level_raw)
    interest_raw = profile.get("interest_tendency", {}).get("directions", "")
    interest = _normalize_interest(interest_raw)

    known_rows = db.fetch_all(
        """SELECT value FROM profiles
           WHERE user_id = ? AND dimension = 'knowledge_base' AND field = 'known_concepts'""",
        (user_id,),
    )
    known = {r["value"] for r in known_rows if r["value"]}
    # 已经练过的主题（学习记录）在重建时保留为已完成
    done_rows = db.fetch_all(
        "SELECT DISTINCT topic FROM learning_records WHERE session_id = ?", (session_id,)
    )
    done_topics = {r["topic"] for r in done_rows if r["topic"]}

    # 3. 确定策略
    strategy = LEVEL_STRATEGY.get(level, LEVEL_STRATEGY["零基础"])

    # 4. 加载 trea 数据
    all_paths = _load_trea_data()
    path_map = {lp["path_id"]: lp for lp in all_paths}
    path_1 = path_map.get("path_1")

    # 5. 选定兴趣方向路径（默认数据分析，而不是爬虫）
    target_path_ids = INTEREST_TO_PATHS.get(interest, ["path_3", "path_4"])
    target_paths = [path_map[pid] for pid in target_path_ids if pid in path_map]
    if not target_paths:
        target_paths = [p for p in [path_map.get("path_3"), path_map.get("path_4")] if p]

    phases = []

    def make_topic(node, available: bool) -> dict:
        title = node["name"]
        if _topic_is_known(title, known) or _topic_is_known(title, done_topics):
            status = "completed"
        elif available:
            status = "available"
        else:
            status = "locked"
        return {
            "topic_id": node["id"],
            "title": title,
            "status": status,
            "estimated_hours": node.get("estimated_hours", 0),
            "difficulty": node.get("difficulty", ""),
            "chapter": node.get("chapter", ""),
        }

    def add_phase(lp: dict):
        nodes = lp.get("nodes", [])
        topics = [make_topic(node, False) for node in nodes]
        phases.append({
            "order": len(phases) + 1,
            "title": lp.get("path_name", ""),
            "status": "locked",
            "progress": 0,
            "estimated_hours": sum(n.get("estimated_hours", 0) for n in nodes),
            "difficulty": lp.get("difficulty", ""),
            "topics": topics,
        })

    # 6. 入门阶段（比较熟练时跳过）
    if path_1 and strategy["mode"] != "skip":
        add_phase(path_1)

    # 7. 兴趣方向（所有方向都先锁上，由 _apply_sequential_status 决定唯一可学主题）
    for tp in target_paths:
        add_phase(tp)

    # 7.5 保留旧进度：已练过 / 已掌握的主题如果不在当前方向里，补一个「已学过的内容」阶段，
    #     否则换方向后用户会觉得之前的进度全部消失了。
    covered = {t["title"] for p in phases for t in p["topics"]}
    node_map = {}
    for lp in all_paths:
        for node in lp.get("nodes", []):
            node_map[node.get("name", "")] = node

    legacy_titles = [t for t in (set(done_topics) | set(known)) if t and t not in covered]
    if legacy_titles:
        legacy_topics = []
        for title in legacy_titles:
            node = node_map.get(title)
            if not node:
                for name, candidate in node_map.items():
                    if _topic_is_known(name, {title}):
                        node = candidate
                        break
            legacy_topics.append({
                "topic_id": node["id"] if node else f"legacy_{len(legacy_topics)}",
                "title": title,
                "status": "completed",
                "estimated_hours": node.get("estimated_hours", 0) if node else 0,
                "difficulty": node.get("difficulty", "") if node else "",
                "chapter": node.get("chapter", "") if node else "",
            })
        phases.append({
            "order": len(phases) + 1,
            "title": LEGACY_PHASE_TITLE,
            "status": "locked",
            "progress": 1,
            "estimated_hours": sum(t["estimated_hours"] for t in legacy_topics),
            "difficulty": "",
            "topics": legacy_topics,
        })

    # 7.7 严格顺序：整条主线只留一个可学主题
    _apply_sequential_status(phases)

    # 8. 推荐下一步：当前唯一 available 的主题
    rec = {}
    for phase in phases:
        for t in phase["topics"]:
            if t["status"] == "available":
                rec = {
                    "topic": t["title"],
                    "reason": f"你的基础是「{level_raw}」，兴趣是「{interest or '未指定'}」；练完这一节就会解锁下一节",
                }
                break
        if rec:
            break

    return {
        "version": 6,
        "phases": phases,
        "recommended_next": rec,
    }


def _path_is_valid(data: dict, session_id: str) -> bool:
    """校验存量路径是否仍然符合「4 条配置路径 + 当前画像」

    不合格的典型：LLM 生成的单方向路径、主题不在配置里、入门用户缺基础阶段。
    """
    phases = data.get("phases") or []
    if not phases:
        return False
    # 旧版本（LLM 生成 / 兴趣映射错误 / 未合并学习记录 / 多主题解锁 / 方向标题带编号）直接重建
    if data.get("version") != 6:
        return False

    all_paths = _load_trea_data()
    valid_names = {lp.get("path_name", "") for lp in all_paths}
    valid_names.add("已学过的内容")
    valid_topic_ids = {
        node["id"] for lp in all_paths for node in lp.get("nodes", [])
    }

    for phase in phases:
        if phase.get("title") not in valid_names:
            return False
        if phase.get("title") == "已学过的内容":
            continue
        for topic in phase.get("topics", []):
            if topic.get("topic_id") not in valid_topic_ids:
                return False

    # 入门/零基础必须包含基础阶段；比较熟练可以跳过
    session = db.fetch_one("SELECT user_id FROM sessions WHERE id = ?", (session_id,))
    if session:
        profile = _get_user_profile(session["user_id"])
        level = _normalize_level(profile.get("knowledge_base", {}).get("level", "零基础"))
        mode = LEVEL_STRATEGY.get(level, LEVEL_STRATEGY["零基础"])["mode"]
        titles = [p.get("title", "") for p in phases]
        if mode != "skip" and not any("入门阶段" in t for t in titles):
            return False

    return True


def _get_or_create_path(session_id: str) -> dict:
    """获取已有路径；不存在或不合格（旧 LLM 单方向路径）则重建"""
    row = db.fetch_one(
        "SELECT id, path_json FROM learning_paths WHERE session_id = ?", (session_id,)
    )
    if row:
        data = json.loads(row["path_json"] or "{}")
        if _path_is_valid(data, session_id):
            return {"path_id": row["id"], **data}
        # 旧路径不合格 → 重建并覆盖同一条记录
        path_data = _build_personalized_phases(session_id)
        try:
            db.execute(
                "UPDATE learning_paths SET path_json = ? WHERE id = ?",
                (json.dumps(path_data, ensure_ascii=False), row["id"]),
            )
        except Exception as e:
            print(f"[learning-path] 重建路径失败: {e}")
        return {"path_id": row["id"], **path_data}

    # 生成个性化路径
    path_data = _build_personalized_phases(session_id)

    import uuid
    path_id = f"path_{uuid.uuid4().hex[:8]}"
    try:
        db.execute(
            """INSERT INTO learning_paths (id, session_id, path_json)
               VALUES (?, ?, ?)""",
            (path_id, session_id, json.dumps(path_data, ensure_ascii=False))
        )
    except Exception:
        pass  # 唯一键冲突时忽略

    path_data["path_id"] = path_id
    return path_data


@router.get("/learning-path/{session_id}")
def get_learning_path(session_id: str):
    """获取个性化学习路径"""
    data = _get_or_create_path(session_id)
    return LearningPathResponse(
        path_id=data.get("path_id", ""),
        generated_at="",
        updated_at="",
        phases=data.get("phases", []),
        recommended_next=data.get("recommended_next", {}),
    )


@router.get("/learning-path/{session_id}/recommendations")
def get_recommendations(session_id: str, count: int = 5):
    """获取推荐资源推送"""
    session_row = db.fetch_one("SELECT user_id FROM sessions WHERE id = ?", (session_id,))
    if not session_row:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="会话不存在")
    user_id = session_row["user_id"]

    # 获取用户画像以做个性化推荐
    profile_rows = db.fetch_all(
        "SELECT dimension, field, value FROM profiles WHERE user_id = ?",
        (user_id,)
    )

    # 获取已有资源：多取一些再按「类型 + 标题」去重，
    # 否则同一句话生成过多次时，推荐里会出现好几张一模一样的卡片。
    resources = db.fetch_all(
        """SELECT id, type, title, topic FROM resources
           WHERE session_id = ? ORDER BY created_at DESC LIMIT ?""",
        (session_id, count * 6)
    )

    recommendations = []
    seen = set()
    for r in resources:
        title = (r["title"] or "").strip()
        if not title:
            continue
        key = (r["type"], title)
        if key in seen:
            continue
        seen.add(key)

        recommendations.append(RecommendationItem(
            resource_id=r["id"],
            title=title,
            type=r["type"],
            reason="最近生成的学习资源",
            priority="high" if not recommendations else "medium",
            match_score=0.0,
        ))
        if len(recommendations) >= count:
            break

    if not recommendations:
        recommendations.append(RecommendationItem(
            resource_id="",
            title="从变量与赋值开始学习吧！",
            type="document",
            reason="这是Python编程的第一步",
            priority="high",
            match_score=0.99,
        ))

    return RecommendationsResponse(recommendations=recommendations)


@router.post("/learning-path/{session_id}/complete")
def complete_topic(session_id: str, req: CompleteTopicRequest):
    """标记学习完成"""
    session_row = db.fetch_one("SELECT user_id FROM sessions WHERE id = ?", (session_id,))
    if not session_row:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="会话不存在")
    user_id = session_row["user_id"]

    # 记录学习行为
    db.execute(
        """INSERT INTO learning_records (session_id, topic, resource_id, time_spent_minutes, self_evaluation)
           VALUES (?, ?, ?, ?, ?)""",
        (session_id, req.topic, req.resource_id, req.time_spent_minutes, req.self_evaluation)
    )

    # 更新画像 — 学习节奏
    if req.time_spent_minutes > 0:
        db.execute(
            """INSERT INTO profiles (user_id, session_id, dimension, field, value, confidence, evidence)
               VALUES (?, ?, 'learning_pace', 'avg_session_minutes', ?, 0.7, ?)""",
            (user_id, session_id, str(req.time_spent_minutes), req.topic)
        )

    # 更新画像 — 知识基础（标记已知概念）
    db.execute(
        """INSERT INTO profiles (user_id, session_id, dimension, field, value, confidence, evidence)
               VALUES (?, ?, 'knowledge_base', 'known_concepts', ?, 0.8, ?)""",
        (user_id, session_id, req.topic, f"完成{req.topic}学习")
    )

    # 更新学习路径 JSON 中的 topic 状态
    path_row = db.fetch_one(
        "SELECT id, path_json FROM learning_paths WHERE session_id = ?",
        (session_id,)
    )

    # 获取或创建 path_data
    if path_row:
        path_data = json.loads(path_row["path_json"] or "{}")
        path_id = path_row["id"]
    else:
        path_data = _build_personalized_phases(session_id)
        path_id = f"path_{uuid.uuid4().hex[:8]}"

    # 更新匹配的 topic / phase 状态
    phases = path_data.get("phases", [])
    for phase in phases:
        for topic in phase.get("topics", []):
            if topic.get("title") == req.topic or topic.get("topic_id") == req.topic:
                topic["status"] = "completed"
        if phase.get("title") == req.topic:
            phase["status"] = "completed"
        topics = phase.get("topics", [])
        if topics and all(t.get("status") == "completed" for t in topics):
            phase["status"] = "completed"
            phase["progress"] = 1.0

    # 严格顺序：只保留下一个可学主题
    _apply_sequential_status(phases)

    # 保存（INSERT 或 UPDATE）
    db.execute(
        """INSERT INTO learning_paths (id, session_id, path_json)
           VALUES (?, ?, ?)
           ON DUPLICATE KEY UPDATE path_json = VALUES(path_json), updated_at = NOW()""",
        (path_id, session_id, json.dumps(path_data, ensure_ascii=False))
    )

    return {
        "path_updated": True,
        "new_recommendations": [],
        "profile_updated_dimensions": ["knowledge_base", "learning_pace"],
    }


# ── 练练手（闯关测验）──

@router.post("/learning-path/{session_id}/practice/start")
def start_practice(session_id: str, req: StartPracticeRequest):
    """为指定主题生成练习题（点击时实时生成）"""
    from app.agents.quiz_gen import quiz_gen_agent

    try:
        quiz_data = quiz_gen_agent.generate_sync(session_id, req.topic)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"题目生成失败: {str(e)}")

    if not quiz_data.get("questions"):
        raise HTTPException(status_code=500, detail="题目生成失败，请重试")

    return quiz_data


@router.post("/learning-path/{session_id}/practice/submit")
def submit_practice(session_id: str, req: SubmitPracticeRequest):
    """提交练习答案，正确率 ≥ 70% 则标记完成并解锁下一阶段"""
    session_row = db.fetch_one("SELECT user_id FROM sessions WHERE id = ?", (session_id,))
    if not session_row:
        raise HTTPException(status_code=404, detail="会话不存在")
    user_id = session_row["user_id"]

    score_pct = round(req.correct / req.total * 100, 1) if req.total > 0 else 0
    passed = score_pct >= 60
    print(f"[practice] 收到提交: topic={req.topic}, score={req.correct}/{req.total}={score_pct}%, passed={passed}")

    # 幂等：同一份练习题、同一个分数重复提交（双击 / 网络重试）不再重复记账。
    # 不同的分数（真的重做了一次）仍然记录。
    if req.resource_id:
        prev = db.fetch_one(
            """SELECT self_evaluation FROM learning_records
               WHERE session_id = ? AND resource_id = ? ORDER BY id DESC LIMIT 1""",
            (session_id, req.resource_id),
        )
        if prev and f"{req.correct}/{req.total}" in (prev["self_evaluation"] or ""):
            return {
                "passed": passed,
                "score_pct": score_pct,
                "path_updated": False,
                "message": "本次结果已记录，无需重复提交。",
            }

    # 记录尝试（使用实际耗时，若前端未传则用题目数估算）
    time_spent = req.time_spent_minutes if req.time_spent_minutes > 0 else max(1, req.total * 2)
    db.execute(
        """INSERT INTO learning_records (session_id, topic, resource_id, time_spent_minutes, self_evaluation)
           VALUES (?, ?, ?, ?, ?)""",
        (session_id, req.topic, req.resource_id, time_spent,
         f"练习得分: {req.correct}/{req.total} ({score_pct}%) - {'通过' if passed else '未通过'}")
    )

    path_updated = False

    if passed:
        # 更新画像 — 学习节奏（用实际耗时）
        db.execute(
            """INSERT INTO profiles (user_id, session_id, dimension, field, value, confidence, evidence)
               VALUES (?, ?, 'learning_pace', 'avg_session_minutes', ?, 0.7, ?)""",
            (user_id, session_id, str(time_spent), req.topic)
        )
        db.execute(
            """INSERT INTO profiles (user_id, session_id, dimension, field, value, confidence, evidence)
               VALUES (?, ?, 'knowledge_base', 'known_concepts', ?, 0.8, ?)""",
            (user_id, session_id, req.topic, f"练习通过{req.topic}({score_pct}%)")
        )

        # 更新学习路径 JSON
        path_row = db.fetch_one(
            "SELECT id, path_json FROM learning_paths WHERE session_id = ?",
            (session_id,)
        )

        if path_row:
            path_data = json.loads(path_row["path_json"] or "{}")
            path_id = path_row["id"]
        else:
            path_data = _build_personalized_phases(session_id)
            path_id = f"path_{uuid.uuid4().hex[:8]}"

        phases = path_data.get("phases", [])
        for phase in phases:
            for topic in phase.get("topics", []):
                if topic.get("title") == req.topic or topic.get("topic_id") == req.topic:
                    topic["status"] = "completed"
            if phase.get("title") == req.topic:
                phase["status"] = "completed"
            topics = phase.get("topics", [])
            if topics and all(t.get("status") == "completed" for t in topics):
                phase["status"] = "completed"
                phase["progress"] = 1.0

        # 严格顺序：只保留下一个可学主题
        _apply_sequential_status(phases)

        db.execute(
            """INSERT INTO learning_paths (id, session_id, path_json)
               VALUES (?, ?, ?)
               ON DUPLICATE KEY UPDATE path_json = VALUES(path_json), updated_at = NOW()""",
            (path_id, session_id, json.dumps(path_data, ensure_ascii=False))
        )

        path_updated = True

    message = (
        f"🎉 恭喜通过！正确率 {score_pct}%，已解锁下一阶段。"
        if passed else
        f"📉 正确率 {score_pct}%，还需达到 60% 才能通过。再接再厉！"
    )

    return {
        "passed": passed,
        "score_pct": score_pct,
        "path_updated": path_updated,
        "message": message,
    }
