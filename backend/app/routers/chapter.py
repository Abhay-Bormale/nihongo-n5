from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.services.selector import select_chapter_items
from backend.app.routers.auth import current_learner_id

router = APIRouter(prefix="/chapter", tags=["chapter"])


@router.get("")
def get_chapter(
    minutes: int = Query(10, ge=5, le=10),
    learner_id: int = Depends(current_learner_id),
    db: Session = Depends(get_db),
):
    items = select_chapter_items(db=db, learner_id=learner_id, minutes=minutes)
    return {"minutes": minutes, "learner_id": learner_id, "count": len(items), "items": items}
