"""Small read projections; no card bodies, scheduler decoding or ORM values."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class DueReview:
    question_id: str
    due_at: datetime


@dataclass(frozen=True, slots=True)
class DueReviews:
    items: tuple[DueReview, ...]
    total: int


@dataclass(frozen=True, slots=True)
class RatingDistribution:
    again: int = 0
    hard: int = 0
    good: int = 0
    easy: int = 0

    @property
    def total(self) -> int:
        return self.again + self.hard + self.good + self.easy


@dataclass(frozen=True, slots=True)
class ReviewStatistics:
    rating_distribution: RatingDistribution
    reviewed_questions: int
    due_count: int
