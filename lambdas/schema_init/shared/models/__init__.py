"""Shared Pydantic models for Learning Path Matcher."""

from .api_models import (
    MatchRequest,
    MatchResponse,
    ContentMetadata,
    Match,
    MatchFactors,
    SuggestedPath,
    FeedbackRequest,
    FeedbackResponse,
    HealthResponse,
    ErrorResponse,
)

from .internal_models import (
    LearningPath,
    CacheEntry,
    HybridMatchResult,
    StepFunctionInput,
    StepFunctionOutput,
)

__all__ = [
    # API models
    "MatchRequest",
    "MatchResponse",
    "ContentMetadata",
    "Match",
    "MatchFactors",
    "SuggestedPath",
    "FeedbackRequest",
    "FeedbackResponse",
    "HealthResponse",
    "ErrorResponse",
    # Internal models
    "LearningPath",
    "CacheEntry",
    "HybridMatchResult",
    "StepFunctionInput",
    "StepFunctionOutput",
]
