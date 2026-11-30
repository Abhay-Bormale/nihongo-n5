from pydantic import BaseModel
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.services.attempts import process_attempt
from backend.app.routers.auth import current_learner_id

router = APIRouter(prefix="/attempt", tags=["attempts"])


class AttemptRequest(BaseModel):
    item_id: str
    option_id: str


class AttemptResponse(BaseModel):
    correct: bool
    correct_option_id: str
    explanation: str
    why_wrong: str | None = None
    error_category: str | None = None
    concept_name: str


@router.post("", response_model=AttemptResponse)
def submit_attempt(
    req: AttemptRequest,
    learner_id: int = Depends(current_learner_id),
    db: Session = Depends(get_db),
):
    result = process_attempt(
        db=db,
        item_id=req.item_id,
        option_id=req.option_id,
        learner_id=learner_id,
    )
    return result
