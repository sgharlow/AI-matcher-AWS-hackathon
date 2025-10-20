"""Internal data models for database and Step Functions communication."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from uuid import UUID


class LearningPath(BaseModel):
    """Learning path entity from database."""

    id: UUID
    name: str
    description: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }


class CacheEntry(BaseModel):
    """Content cache entry from database."""

    id: UUID
    url: str
    url_hash: str
    content_type: Optional[str] = None
    metadata: Dict[str, Any]
    embedding: Optional[List[float]] = None
    matches: List[Dict[str, Any]]
    suggested_new_path: Optional[Dict[str, Any]] = None
    extraction_timestamp: datetime
    cache_expires_at: datetime
    processing_time_ms: Optional[int] = None
    extraction_confidence: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }


class HybridMatchResult(BaseModel):
    """Result from hybrid_match_learning_paths database function."""

    path_id: UUID
    path_name: str
    path_description: Optional[str] = None
    vector_similarity: float
    keyword_overlap: float
    combined_score: float

    model_config = {
        "from_attributes": True
    }


# ============================================================================
# Step Functions Workflow Models
# ============================================================================

class StepFunctionInput(BaseModel):
    """Input to Step Functions Express Workflow."""

    request_id: str = Field(
        ...,
        description="Unique request identifier"
    )
    url: str = Field(
        ...,
        description="URL to analyze"
    )
    force_refresh: bool = Field(
        default=False,
        description="Bypass cache"
    )
    include_reasoning: bool = Field(
        default=True,
        description="Include detailed reasoning"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "request_id": "req_a3f8b2c1d4e5",
                    "url": "https://www.coursera.org/learn/machine-learning",
                    "force_refresh": False,
                    "include_reasoning": True
                }
            ]
        }
    }


class CacheCheckOutput(BaseModel):
    """Output from cache_checker Lambda."""

    request_id: str
    url: str
    force_refresh: bool
    include_reasoning: bool
    cache_hit: bool
    cached_result: Optional[Dict[str, Any]] = None

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "request_id": "req_a3f8b2c1d4e5",
                    "url": "https://www.coursera.org/learn/machine-learning",
                    "force_refresh": False,
                    "include_reasoning": True,
                    "cache_hit": True,
                    "cached_result": {
                        "metadata": {},
                        "matches": [],
                        "processing_time_ms": 4327
                    }
                }
            ]
        }
    }


class ContentAnalyzerOutput(BaseModel):
    """Output from content_analyzer Lambda."""

    request_id: str
    url: str
    include_reasoning: bool
    metadata: Dict[str, Any]
    embedding: List[float]
    keywords: List[str]
    extraction_confidence: float
    analysis_time_ms: int

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "request_id": "req_a3f8b2c1d4e5",
                    "url": "https://www.coursera.org/learn/machine-learning",
                    "include_reasoning": True,
                    "metadata": {
                        "title": "Machine Learning Specialization",
                        "author": "Andrew Ng",
                        "topics": ["supervised learning", "neural networks"]
                    },
                    "embedding": [0.1, 0.2],  # Truncated for example
                    "keywords": ["machine", "learning", "python"],
                    "extraction_confidence": 0.92,
                    "analysis_time_ms": 2847
                }
            ]
        }
    }


class HybridMatcherOutput(BaseModel):
    """Output from hybrid_matcher Lambda."""

    request_id: str
    url: str
    metadata: Dict[str, Any]
    matches: List[Dict[str, Any]]
    suggested_new_path: Optional[Dict[str, Any]] = None
    embedding: List[float]
    matching_time_ms: int

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "request_id": "req_a3f8b2c1d4e5",
                    "url": "https://www.coursera.org/learn/machine-learning",
                    "metadata": {
                        "title": "Machine Learning Specialization"
                    },
                    "matches": [
                        {
                            "learning_path": "Mathematical Foundations for AI",
                            "confidence": 0.87,
                            "reasoning": "Course covers linear algebra",
                            "match_factors": {
                                "semantic_similarity": 0.89,
                                "keyword_overlap": 0.75,
                                "topic_coverage": 0.92
                            }
                        }
                    ],
                    "suggested_new_path": None,
                    "embedding": [0.1, 0.2],  # Truncated
                    "matching_time_ms": 1234
                }
            ]
        }
    }


class StepFunctionOutput(BaseModel):
    """Final output from Step Functions workflow."""

    request_id: str
    url: str
    metadata: Dict[str, Any]
    matches: List[Dict[str, Any]]
    suggested_new_path: Optional[Dict[str, Any]] = None
    cached: bool
    cache_expires_at: Optional[datetime] = None
    processing_time_ms: int
    original_processing_time_ms: Optional[int] = None

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "request_id": "req_a3f8b2c1d4e5",
                    "url": "https://www.coursera.org/learn/machine-learning",
                    "metadata": {
                        "title": "Machine Learning Specialization",
                        "extraction_confidence": 0.92
                    },
                    "matches": [
                        {
                            "learning_path": "Mathematical Foundations for AI",
                            "confidence": 0.87
                        }
                    ],
                    "suggested_new_path": None,
                    "cached": True,
                    "cache_expires_at": "2025-11-14T20:15:30Z",
                    "processing_time_ms": 127,
                    "original_processing_time_ms": 4327
                }
            ]
        }
    }
