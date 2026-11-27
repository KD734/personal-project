"""智能辅导 API（加分项 — 骨架）"""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["智能辅导"])


@router.get("/tutoring/{session_id}")
def get_tutoring_history(session_id: str, page: int = 1, size: int = 20):
    """获取答疑历史"""
    return {
        "total": 0,
        "questions": [],
    }
