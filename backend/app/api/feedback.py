"""Feedback API router for recording user ratings (thumbs up/down) on execution answers."""

from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Session

from app.api.auth import UserResponse, get_current_user
from app.db.models import Base
from app.db.session import get_db

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackModel(Base):
    """Database model for user response ratings."""
    __tablename__ = "feedbacks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    message_id = Column(Integer, ForeignKey("messages.id", ondelete="CASCADE"), nullable=True)
    conversation_id = Column(String(36), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    rating = Column(String(10), nullable=False)  # 'up' or 'down'
    comment = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class FeedbackCreate(BaseModel):
    """User feedback submission payload."""
    message_id: Optional[int] = Field(None, description="Optional target message ID")
    conversation_id: Optional[str] = Field(None, description="Optional conversation ID")
    rating: str = Field(..., pattern="^(up|down)$", description="Thumb rating: 'up' or 'down'")
    comment: Optional[str] = Field(None, max_length=1000, description="Optional text feedback")


class FeedbackResponse(BaseModel):
    """Feedback response envelope."""
    status: str
    id: int
    rating: str


@router.post("", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    body: FeedbackCreate,
    current_user: Optional[UserResponse] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    """Record user feedback rating (thumbs up / thumbs down) on query responses."""
    user_id = current_user.id if current_user else None

    fb = FeedbackModel(
        message_id=body.message_id,
        conversation_id=body.conversation_id,
        user_id=user_id,
        rating=body.rating,
        comment=body.comment,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)

    return FeedbackResponse(status="recorded", id=fb.id, rating=fb.rating)
