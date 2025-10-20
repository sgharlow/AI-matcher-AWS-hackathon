"""API request/response models matching OpenAPI specification."""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, HttpUrl, field_validator
from enum import Enum


class ContentType(str, Enum):
    """Content type enumeration."""
    COURSE = "course"
    VIDEO = "video"
    ARTICLE = "article"
    TUTORIAL = "tutorial"
    DOCUMENTATION = "documentation"


class DifficultyLevel(str, Enum):
    """Difficulty level enumeration."""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class ActualEngagement(str, Enum):
    """User engagement action enumeration."""
    ENROLLED = "enrolled"
    BOOKMARKED = "bookmarked"
    DISMISSED = "dismissed"
    COMPLETED = "completed"
    SHARED = "shared"


# ============================================================================
# Request Models
# ============================================================================

class MatchRequest(BaseModel):
    """Request to analyze URL and match to learning paths."""

    url: HttpUrl = Field(
        ...,
        description="Educational content URL to analyze",
        examples=["https://www.coursera.org/learn/machine-learning"]
    )
    force_refresh: bool = Field(
        default=False,
        description="Bypass cache and force re-analysis"
    )
    include_reasoning: bool = Field(
        default=True,
        description="Include detailed reasoning in response"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "url": "https://www.coursera.org/learn/machine-learning",
                    "force_refresh": False,
                    "include_reasoning": True
                }
            ]
        }
    }


class FeedbackRequest(BaseModel):
    """User feedback on match quality."""

    request_id: str = Field(
        ...,
        description="Request ID from original match response",
        examples=["req_a3f8b2c1d4e5"]
    )
    learning_path: str = Field(
        ...,
        description="Learning path that received feedback",
        examples=["Mathematical Foundations for AI"]
    )
    was_helpful: Optional[bool] = Field(
        default=None,
        description="Was this match helpful?"
    )
    actual_engagement: Optional[ActualEngagement] = Field(
        default=None,
        description="What action did the user take?"
    )
    user_rating: Optional[int] = Field(
        default=None,
        ge=1,
        le=5,
        description="1-5 star rating"
    )

    @field_validator('user_rating')
    @classmethod
    def validate_rating(cls, v):
        if v is not None and (v < 1 or v > 5):
            raise ValueError('user_rating must be between 1 and 5')
        return v


# ============================================================================
# Response Models
# ============================================================================

class MatchFactors(BaseModel):
    """Breakdown of match scoring factors."""

    semantic_similarity: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Vector embedding similarity score",
        examples=[0.89]
    )
    keyword_overlap: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Keyword overlap score",
        examples=[0.75]
    )
    topic_coverage: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Percentage of learning path topics covered",
        examples=[0.92]
    )


class Match(BaseModel):
    """Single learning path match with confidence and reasoning."""

    learning_path: str = Field(
        ...,
        description="Matched learning path name",
        examples=["Mathematical Foundations for AI"]
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score for this match",
        examples=[0.87]
    )
    reasoning: str = Field(
        ...,
        description="Detailed explanation of why this match was selected",
        examples=["Course covers linear algebra and optimization heavily used in ML"]
    )
    match_factors: MatchFactors = Field(
        ...,
        description="Breakdown of match scoring factors"
    )


class ContentMetadata(BaseModel):
    """Extracted content metadata."""

    title: str = Field(
        ...,
        description="Extracted content title",
        examples=["Machine Learning Specialization"]
    )
    author: Optional[str] = Field(
        default=None,
        description="Content author/instructor",
        examples=["Andrew Ng"]
    )
    duration: Optional[str] = Field(
        default=None,
        description="Estimated duration",
        examples=["3 months"]
    )
    description: Optional[str] = Field(
        default=None,
        description="Content description"
    )
    topics: List[str] = Field(
        default_factory=list,
        description="Extracted topics/concepts",
        examples=[["supervised learning", "neural networks", "ML algorithms"]]
    )
    keywords: List[str] = Field(
        default_factory=list,
        description="Extracted keywords"
    )
    content_type: Optional[ContentType] = Field(
        default=None,
        description="Detected content type"
    )
    difficulty_level: Optional[DifficultyLevel] = Field(
        default=None,
        description="Estimated difficulty level"
    )
    language: str = Field(
        default="en",
        description="Content language code"
    )
    extraction_confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score for metadata extraction",
        examples=[0.92]
    )


class SuggestedPath(BaseModel):
    """Suggested new learning path when no good matches exist."""

    name: str = Field(
        ...,
        description="Suggested new learning path name",
        examples=["Quantum Computing Applications"]
    )
    reasoning: str = Field(
        ...,
        description="Why this new path is needed",
        examples=["No existing paths cover quantum computing topics adequately"]
    )
    extracted_topics: List[str] = Field(
        ...,
        description="Topics that would belong to this new path",
        examples=[["quantum algorithms", "quantum cryptography", "quantum blockchain"]]
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence in suggestion",
        examples=[0.82]
    )


class MatchResponse(BaseModel):
    """Response from /match endpoint."""

    request_id: str = Field(
        ...,
        description="Unique request identifier",
        examples=["req_a3f8b2c1d4e5"]
    )
    url: str = Field(
        ...,
        description="Analyzed URL"
    )
    metadata: ContentMetadata = Field(
        ...,
        description="Extracted content metadata"
    )
    matches: List[Match] = Field(
        ...,
        min_length=0,
        max_length=3,
        description="Top 3 learning path matches (may be <3 if low confidence)"
    )
    suggested_new_path: Optional[SuggestedPath] = Field(
        default=None,
        description="Suggested new learning path if no good matches (all confidence <0.3)"
    )
    cached: bool = Field(
        ...,
        description="Was this result served from cache?"
    )
    cache_expires_at: Optional[datetime] = Field(
        default=None,
        description="When cached result expires (if cached=true)"
    )
    processing_time_ms: int = Field(
        ...,
        description="Total processing time in milliseconds",
        examples=[4327]
    )
    original_processing_time_ms: Optional[int] = Field(
        default=None,
        description="Original processing time (if cached=true)"
    )


class FeedbackResponse(BaseModel):
    """Response from /feedback endpoint."""

    feedback_id: str = Field(
        ...,
        description="Unique feedback record ID"
    )
    message: str = Field(
        ...,
        examples=["Feedback recorded successfully"]
    )


class HealthResponse(BaseModel):
    """Response from /health endpoint."""

    status: str = Field(
        ...,
        description="API health status",
        examples=["healthy"]
    )
    version: str = Field(
        ...,
        description="API version",
        examples=["1.0.0"]
    )
    timestamp: datetime = Field(
        ...,
        description="Current server timestamp"
    )
    region: str = Field(
        ...,
        description="AWS region",
        examples=["us-east-1"]
    )


class ErrorResponse(BaseModel):
    """Error response."""

    error: str = Field(
        ...,
        description="Error type",
        examples=["ValidationError"]
    )
    message: str = Field(
        ...,
        description="Human-readable error message",
        examples=["Invalid URL format"]
    )
    request_id: Optional[str] = Field(
        default=None,
        description="Request ID if available"
    )
    details: Optional[dict] = Field(
        default=None,
        description="Additional error details"
    )
