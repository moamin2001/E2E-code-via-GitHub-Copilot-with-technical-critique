"""Domain and API schemas (pydantic v2)."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Status(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    priority: int = Field(default=3, ge=1, le=5, strict=True)  # strict: rejects true / 2.0 / "2"

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title must not be blank")
        return v


class TaskUpdate(BaseModel):
    """Partial update: only fields that are sent are changed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    priority: Optional[int] = Field(default=None, ge=1, le=5, strict=True)
    status: Optional[Status] = None

    @model_validator(mode="after")
    def no_explicit_nulls(self) -> "TaskUpdate":
        # "Omitted" means unchanged; an explicit null would try to NULL a NOT NULL column.
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} must not be null")
        return self


class Task(BaseModel):
    id: int
    title: str
    description: str
    priority: int
    status: Status
    created_at: datetime
    updated_at: datetime
