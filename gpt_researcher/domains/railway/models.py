"""Data models for railway-domain research planning."""

from pydantic import BaseModel, Field, field_validator

from ...utils.enum import ResearchIntent


class ResearchPlan(BaseModel):
    intent: ResearchIntent
    sub_queries: list[str] = Field(min_length=5, max_length=8)
    expected_evidence_fields: list[str] = Field(min_length=1)

    @field_validator("sub_queries", "expected_evidence_fields")
    @classmethod
    def reject_empty_values(cls, values: list[str]) -> list[str]:
        if any(not value.strip() for value in values):
            raise ValueError("plan values must not be empty")
        return values
