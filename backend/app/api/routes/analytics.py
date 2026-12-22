from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.analytics import AnalyticsOverviewResponse, ProductivitySummaryResponse
from app.services.progress import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def get_analytics_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsOverviewResponse:
    """Return goal, milestone, task, overdue, today's sessions, and adherence summaries."""
    return analytics_service.get_overview(db, current_user)


@router.get("/productivity", response_model=ProductivitySummaryResponse)
def get_productivity_summary(
    days: int = Query(default=7, description="Rolling window in days (7 or 30)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductivitySummaryResponse:
    """Return daily planned vs. actual productivity minutes for 7-day or 30-day windows."""
    if days not in (7, 30):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="days must be 7 or 30",
        )
    return analytics_service.get_productivity(db, current_user, days=days)
