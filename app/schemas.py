"""Pydantic models for the survey response and admin views."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


# Allowed capability codes — must match what the front-end sends.
ALLOWED_CAPS: tuple[str, ...] = (
    "C",  # Curiosity
    "O",  # Ownership
    "M",  # Metacognition
    "M",  # Mindset
    "E",  # Empathy
    "R",  # Reasoning
    "C",  # Creativity / Critical thinking
    "E",  # Engage
)


class ResponseIn(BaseModel):
    """Payload posted by the user-facing form."""

    name: str = Field(..., min_length=1, max_length=80, description="Faculty member's name (required)")
    dept: str = Field(..., min_length=1, max_length=120, description="Department")
    scores: List[int] = Field(..., min_length=8, max_length=8, description="Capability scores 1-5")
    retention: int = Field(..., ge=0, le=100, description="Self-estimated retention %")
    stop: str = Field(..., min_length=1, max_length=1000, description="What they will STOP doing")

    @field_validator("scores")
    @classmethod
    def _all_scores_in_range(cls, v: List[int]) -> List[int]:
        if any(s < 1 or s > 5 for s in v):
            raise ValueError("Each score must be between 1 and 5.")
        return v

    @field_validator("name", "dept", "stop")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class ResponseOut(BaseModel):
    """A single row returned to the admin dashboard."""

    id: str
    name: str
    dept: str
    scores: List[int]
    retention: int
    stop: str
    created_at: datetime


class AdminLogin(BaseModel):
    username: str
    password: str


class StatsOut(BaseModel):
    total: int
    avg_retention: float
    per_capability_avg: List[float]
    per_dept_counts: dict[str, int]
