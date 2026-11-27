"""资源管理 API"""

import json
from fastapi import APIRouter, HTTPException
from app.core.text_utils import strip_external_links
from app.db.sqlite_client import db
from app.models.resource import (
    ResourceItem, ResourceListResponse, ResourceDetail,
    ResourceMeta, ResourceFeedbackRequest
)

router = APIRouter(prefix="/api", tags=["学习资源"])


@router.get("/resources/{session_id}")
def list_resources(
    session_id: str,
    type: str = "",
    topic: str = "",
    page: int = 1,
    size: int = 20
):
    """获取已生成资源列表"""
    # 构建查询
    where_clauses = ["session_id = ?"]
    params = [session_id]

    if type:
        where_clauses.append("type = ?")
        params.append(type)
    if topic:
        where_clauses.append("topic LIKE ?")
        params.append(f"%{topic}%")

    where_sql = " AND ".join(where_clauses)

    # 总数
    count_row = db.fetch_one(
        f"SELECT COUNT(*) as cnt FROM resources WHERE {where_sql}",
        tuple(params)
    )
    total = count_row["cnt"] if count_row else 0

    # 分页查询（多取一些，用于按「类型 + 标题」去重）
    offset = (page - 1) * size
    rows = db.fetch_all(
        f"""SELECT id, type, title, topic, metadata_json, user_rating, created_at
            FROM resources
            WHERE {where_sql}
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?""",
        tuple(params + [size * 3, offset])
    )

    resources = []
    seen = set()
    for r in rows:
        key = (r["type"], (r["title"] or "").strip())
        if key in seen:
            continue
        seen.add(key)
        if len(resources) >= size:
            break

        meta = json.loads(r["metadata_json"] or "{}")
        resources.append(ResourceItem(
            resource_id=r["id"],
            type=r["type"],
            title=r["title"],
            topic=r["topic"] or "",
            generated_by=meta.get("generated_by", "content_gen"),
            created_at=r["created_at"] or "",
            metadata=ResourceMeta(**meta) if meta else ResourceMeta(),
            user_rating=r["user_rating"] or 0.0,
        ))

    # total 用去重后的可见数量，避免分页器显示「还有更多」但翻不到
    return ResourceListResponse(total=len(resources), page=page, resources=resources)


@router.get("/resources/{session_id}/{resource_id}")
def get_resource(session_id: str, resource_id: str):
    """获取单个资源详情"""
    row = db.fetch_one(
        "SELECT * FROM resources WHERE id = ? AND session_id = ?",
        (resource_id, session_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="资源不存在")

    meta = json.loads(row["metadata_json"] or "{}")

    return ResourceDetail(
        resource_id=row["id"],
        type=row["type"],
        title=row["title"],
        content=strip_external_links(row["content"] or ""),
        topic=row["topic"] or "",
        difficulty=meta.get("difficulty", "入门"),
        prerequisites=meta.get("prerequisites", []),
        references=meta.get("references", []),
        related_resources=meta.get("related_resources", []),
        created_at=row["created_at"] or "",
    )


@router.post("/resources/{session_id}/{resource_id}/feedback")
def submit_feedback(session_id: str, resource_id: str, req: ResourceFeedbackRequest):
    """提交资源反馈"""
    row = db.fetch_one(
        "SELECT id FROM resources WHERE id = ? AND session_id = ?",
        (resource_id, session_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="资源不存在")

    # 更新评分
    db.execute(
        "UPDATE resources SET user_rating = ? WHERE id = ?",
        (req.rating, resource_id)
    )

    # 如果反馈难度不匹配，更新画像
    if req.difficulty_feedback in ("太难", "太简单"):
        session_row = db.fetch_one("SELECT user_id FROM sessions WHERE id = ?", (session_id,))
        user_id = session_row["user_id"] if session_row else None
        if user_id:
            db.execute(
                """INSERT INTO profiles (user_id, session_id, dimension, field, value, confidence, evidence)
                   VALUES (?, ?, 'learning_style', 'difficulty_preference', ?, 0.7, ?)""",
                (user_id, session_id, req.difficulty_feedback, req.comment or "")
            )

    return {
        "received": True,
        "profile_updated_dimensions": ["learning_style"] if req.difficulty_feedback in ("太难", "太简单") else []
    }
