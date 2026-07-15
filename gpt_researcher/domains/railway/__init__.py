"""Railway fault-diagnosis research domain."""

from .models import ResearchPlan
from .planner import plan

__all__ = ["ResearchPlan", "plan"]
