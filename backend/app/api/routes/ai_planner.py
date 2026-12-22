from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.ai_planner import (
    GoalApproveRequest,
    GoalApproveResponse,
    GoalParseRequest,
    GoalParseResponse,
)
from app.services.goal_parser import approval_service, parser

router = APIRouter(prefix="/ai/goals", tags=["AI Planner"])


@router.post("/parse", response_model=GoalParseResponse)
def parse_goal(
    payload: GoalParseRequest,
    current_user: User = Depends(get_current_user),
) -> GoalParseResponse:
    """Parse a natural-language goal into an editable structured preview without DB writes."""
    return parser.parse_natural_language_goal(current_user, payload)


@router.post("/approve", response_model=GoalApproveResponse, status_code=status.HTTP_201_CREATED)
def approve_goal(
    payload: GoalApproveRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GoalApproveResponse:
    """Atomically validate and persist a user-approved AI goal plan."""
    return approval_service.approve_and_save_plan(
        db,
        current_user.id,
        payload,
        idempotency_key=idempotency_key,
    )
