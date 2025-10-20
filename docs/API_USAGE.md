# Learning Matcher API - Usage Guide

## Overview

The Learning Matcher API is an AI-powered service that analyzes educational content URLs and matches them to relevant learning paths. It combines semantic understanding (Amazon Bedrock) with vector similarity search (pgvector) to provide highly accurate recommendations.

**API Endpoint**: `https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/`

## Authentication

Currently, the API does not require authentication. API key authentication is configured in the infrastructure but not enforced (set to `api_key_required=False`).

**Future**: To enable API keys, update the API Gateway methods in `infrastructure/stack.py` to set `api_key_required=True`.

## Endpoints

### 1. POST /match

Analyzes a URL and returns the top 3 learning path matches.

**Request:**
```http
POST /match
Content-Type: application/json

{
  "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
  "force_refresh": false,
  "include_reasoning": true
}
```

**Request Parameters:**
- `url` (required, string): The URL to analyze
- `force_refresh` (optional, boolean, default: false): Bypass cache and force fresh analysis
- `include_reasoning` (optional, boolean, default: true): Include detailed reasoning in matches

**Response (200 OK):**
```json
{
  "request_id": "req_abc123def45",
  "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
  "metadata": {
    "title": "Tensors - PyTorch Tutorials",
    "description": "Learn the basics of tensors in PyTorch",
    "content_type": "tutorial",
    "extraction_confidence": 0.92
  },
  "matches": [
    {
      "learning_path": "Deep Learning Fundamentals",
      "confidence": 0.89,
      "reasoning": "This content covers tensor operations and neural network basics, which are core concepts in deep learning...",
      "match_factors": {
        "semantic_similarity": 0.91,
        "keyword_overlap": 0.76,
        "topic_coverage": 0.82
      }
    },
    {
      "learning_path": "PyTorch and TensorFlow Mastery",
      "confidence": 0.85,
      "reasoning": "The tutorial specifically focuses on PyTorch tensors...",
      "match_factors": {
        "semantic_similarity": 0.88,
        "keyword_overlap": 0.79,
        "topic_coverage": 0.74
      }
    },
    {
      "learning_path": "Computer Vision with Deep Learning",
      "confidence": 0.72,
      "reasoning": "Tensor operations are foundational for computer vision tasks...",
      "match_factors": {
        "semantic_similarity": 0.74,
        "keyword_overlap": 0.68,
        "topic_coverage": 0.69
      }
    }
  ],
  "suggested_new_path": null,
  "cached": false,
  "cache_expires_at": "2025-11-17T14:32:18Z",
  "processing_time_ms": 4523,
  "original_processing_time_ms": null
}
```

**Response Fields:**
- `request_id`: Unique identifier for this request (used for feedback)
- `url`: The analyzed URL (normalized)
- `metadata`: Extracted content metadata
  - `title`: Page title
  - `description`: Page description/summary
  - `content_type`: Type of content (tutorial, documentation, article, etc.)
  - `extraction_confidence`: Confidence in content extraction (0-1)
- `matches`: Array of top 3 learning path matches (ordered by confidence)
  - `learning_path`: Name of the matched learning path
  - `confidence`: Overall match confidence (0-1)
  - `reasoning`: LLM-generated explanation for the match
  - `match_factors`: Detailed scoring breakdown
    - `semantic_similarity`: Vector similarity score
    - `keyword_overlap`: Keyword matching score
    - `topic_coverage`: Topic alignment score
- `suggested_new_path`: Suggested new learning path if no good matches found (null if matches are sufficient)
  - `name`: Suggested path name
  - `reasoning`: Why this path should be created
- `cached`: Whether this result came from cache
- `cache_expires_at`: When this cached result expires (30 days from first request)
- `processing_time_ms`: Total processing time in milliseconds
- `original_processing_time_ms`: Original processing time if cached (null for fresh requests)

**Error Responses:**

**400 Bad Request - Invalid URL:**
```json
{
  "error": "InvalidURL",
  "message": "URL must be a valid HTTP/HTTPS URL",
  "request_id": "req_xyz789"
}
```

**400 Bad Request - Missing URL:**
```json
{
  "error": "ValidationError",
  "message": "Missing required field: url",
  "request_id": "req_xyz789"
}
```

**500 Internal Server Error:**
```json
{
  "error": "WorkflowExecutionError",
  "message": "Workflow execution failed: ContentExtractionError",
  "request_id": "req_xyz789"
}
```

---

### 2. POST /feedback

Submit feedback on match quality to help improve the system.

**Request:**
```http
POST /feedback
Content-Type: application/json

{
  "request_id": "req_abc123def45",
  "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
  "learning_path": "Deep Learning Fundamentals",
  "confidence_score": 0.89,
  "was_helpful": true,
  "actual_engagement": "completed",
  "user_rating": 5
}
```

**Request Parameters:**
- `request_id` (required, string): The request_id from the /match response
- `url` (optional, string): The URL that was matched
- `learning_path` (required, string): The learning path that was selected
- `confidence_score` (optional, number): The confidence score for this match
- `was_helpful` (optional, boolean): Whether the match was helpful
- `actual_engagement` (optional, string): User's actual engagement level (completed, in-progress, abandoned)
- `user_rating` (optional, integer): User rating 1-5

**Response (201 Created):**
```json
{
  "feedback_id": "fb3a1c6e-b3b1-46ad-86a4-4a097cdbf82c",
  "message": "Feedback recorded successfully"
}
```

**Response Fields:**
- `feedback_id`: UUID of the stored feedback record
- `message`: Confirmation message

**Error Responses:**

**400 Bad Request - Missing Required Fields:**
```json
{
  "error": "ValidationError",
  "message": "Missing required fields: request_id, learning_path",
  "request_id": "req_xyz789"
}
```

---

### 3. GET /health

Health check endpoint to verify API availability.

**Request:**
```http
GET /health
```

**Response (200 OK):**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2025-10-18T14:32:18Z",
  "region": "us-east-1"
}
```

**Response Fields:**
- `status`: Health status ("healthy" or "unhealthy")
- `version`: API version
- `timestamp`: Current server timestamp (UTC)
- `region`: AWS region where the API is deployed

---

## Usage Examples

### Python

```python
import requests
import json

API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1"

# Analyze a URL
def analyze_url(url, force_refresh=False):
    response = requests.post(
        f"{API_ENDPOINT}/match",
        json={"url": url, "force_refresh": force_refresh},
        timeout=120
    )

    if response.status_code == 200:
        data = response.json()
        print(f"Request ID: {data['request_id']}")
        print(f"Cached: {data['cached']}")
        print(f"Processing time: {data['processing_time_ms']}ms")
        print(f"\nTop Match:")
        top_match = data['matches'][0]
        print(f"  {top_match['learning_path']} ({top_match['confidence']:.2f})")
        print(f"  Reasoning: {top_match['reasoning'][:100]}...")
        return data
    else:
        print(f"Error: {response.status_code}")
        print(response.json())
        return None

# Submit feedback
def submit_feedback(request_id, learning_path, was_helpful, user_rating):
    response = requests.post(
        f"{API_ENDPOINT}/feedback",
        json={
            "request_id": request_id,
            "learning_path": learning_path,
            "was_helpful": was_helpful,
            "user_rating": user_rating
        },
        timeout=30
    )

    if response.status_code == 201:
        data = response.json()
        print(f"Feedback submitted: {data['feedback_id']}")
        return True
    else:
        print(f"Error: {response.status_code}")
        return False

# Example usage
result = analyze_url("https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html")
if result:
    submit_feedback(
        request_id=result['request_id'],
        learning_path=result['matches'][0]['learning_path'],
        was_helpful=True,
        user_rating=5
    )
```

### cURL

```bash
# Analyze a URL
curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
    "force_refresh": false
  }'

# Submit feedback
curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/feedback \
  -H "Content-Type: application/json" \
  -d '{
    "request_id": "req_abc123def45",
    "learning_path": "Deep Learning Fundamentals",
    "was_helpful": true,
    "user_rating": 5
  }'

# Health check
curl https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/health
```

### JavaScript/Node.js

```javascript
const API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1";

// Analyze a URL
async function analyzeUrl(url, forceRefresh = false) {
  try {
    const response = await fetch(`${API_ENDPOINT}/match`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, force_refresh: forceRefresh })
    });

    if (response.ok) {
      const data = await response.json();
      console.log(`Request ID: ${data.request_id}`);
      console.log(`Cached: ${data.cached}`);
      console.log(`Processing time: ${data.processing_time_ms}ms`);
      console.log(`\nTop Match:`);
      const topMatch = data.matches[0];
      console.log(`  ${topMatch.learning_path} (${topMatch.confidence.toFixed(2)})`);
      console.log(`  Reasoning: ${topMatch.reasoning.substring(0, 100)}...`);
      return data;
    } else {
      console.error(`Error: ${response.status}`);
      const error = await response.json();
      console.error(error);
      return null;
    }
  } catch (error) {
    console.error(`Request failed: ${error.message}`);
    return null;
  }
}

// Submit feedback
async function submitFeedback(requestId, learningPath, wasHelpful, userRating) {
  try {
    const response = await fetch(`${API_ENDPOINT}/feedback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        request_id: requestId,
        learning_path: learningPath,
        was_helpful: wasHelpful,
        user_rating: userRating
      })
    });

    if (response.ok) {
      const data = await response.json();
      console.log(`Feedback submitted: ${data.feedback_id}`);
      return true;
    } else {
      console.error(`Error: ${response.status}`);
      return false;
    }
  } catch (error) {
    console.error(`Request failed: ${error.message}`);
    return false;
  }
}

// Example usage
(async () => {
  const result = await analyzeUrl("https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html");
  if (result) {
    await submitFeedback(
      result.request_id,
      result.matches[0].learning_path,
      true,
      5
    );
  }
})();
```

---

## Performance Characteristics

**Validated Performance Metrics** (from comprehensive testing):
- **Cache Hit**: p50=700ms, p95=1.2s (75% hit rate achieved)
- **Cache Miss**: p50=13.6s, p95=15.3s
- **Skip Matching**: ~8s average (for low-quality content)
- **Concurrent (10 requests)**: 2.9s average
- **Timeout**: 120 seconds (API Gateway maximum)
- **Rate Limits**: 100 requests/second, 200 burst (configured in API Gateway)

**Cache Behavior:**
- Results are cached for 30 days based on normalized URL
- **75% cache hit rate** achieved in production testing
- **18.2x speedup** from caching
- Use `force_refresh=true` to bypass cache
- Cache key: Normalized URL (lowercase, sorted query params, no trailing slash)

---

## Response Headers

All responses include:
- `Content-Type: application/json`
- `X-Request-ID: <request_id>` - Unique request identifier for debugging

---

## Best Practices

1. **Handle Timeouts**: Set appropriate timeouts (recommended: 120s for /match, 30s for /feedback)
2. **Cache Awareness**: Check the `cached` field to understand response freshness
3. **Error Handling**: Always check status codes and handle errors gracefully
4. **Submit Feedback**: Help improve the system by submitting feedback on match quality
5. **Retry Logic**: Implement exponential backoff for 500 errors
6. **Request ID**: Store `request_id` for feedback submission and debugging

---

## Monitoring and Observability

### CloudWatch Dashboard

View real-time metrics at:
**CloudWatch Console** > **Dashboards** > **LearningMatcherMetrics**

**Available Metrics:**
- API Request Volume
- API Latency (P50, P95, P99)
- Error Rates (4XX, 5XX)
- Lambda Performance (invocations, duration)
- Lambda Errors
- Workflow Failures

### CloudWatch Alarms

Three alarms are configured:
1. **HighErrorRate**: Triggers when 5XX errors exceed 10 in 10 minutes
2. **HighLatency**: Triggers when API latency exceeds 10 seconds
3. **LambdaErrors**: Triggers when Lambda errors exceed 5 in 10 minutes

### X-Ray Tracing

Distributed tracing is enabled for all components. View traces at:
**X-Ray Console** > **Service Map** / **Traces**

**Trace includes:**
- API Gateway request/response
- Lambda execution (all 6 functions)
- Step Functions workflow execution
- Aurora PostgreSQL queries (via asyncpg)

---

## Support and Issues

For issues or questions:
- **API Issues**: Check CloudWatch Logs for detailed error messages
- **Performance Issues**: View X-Ray traces for bottleneck identification
- **Feature Requests**: Create an issue in the project repository

---

## Changelog

### Version 1.0.0 (2025-10-18)
- Initial release
- Core functionality: URL analysis, hybrid matching, caching
- Endpoints: /match, /feedback, /health
- Feedback storage implemented
- API metrics collection implemented
- CloudWatch dashboard and alarms added
- X-Ray tracing enabled
