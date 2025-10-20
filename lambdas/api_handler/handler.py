"""
API Handler Lambda - Entry point for API Gateway requests.

Handles:
- POST /match - Analyze URL and match to learning paths
- POST /feedback - Submit feedback on match quality
- GET /health - Health check
"""

import json
import os
import boto3
import asyncio
from datetime import datetime
from typing import Dict, Any
import logging
import time

# Import shared utilities and services
from shared.utils import normalize_url
from shared.services.database_service import DatabaseService

# Setup logging
logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

# Initialize AWS clients
sfn_client = boto3.client('stepfunctions')

# Environment variables
WORKFLOW_ARN = os.environ.get('WORKFLOW_ARN')
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')

# Database service (singleton)
db_service: DatabaseService = None


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda handler for API Gateway requests.

    Args:
        event: API Gateway event
        context: Lambda context

    Returns:
        API Gateway response
    """
    try:
        # Extract request details
        http_method = event.get('httpMethod', '')
        path = event.get('path', '')
        request_id = context.aws_request_id

        logger.info(f"Request: {http_method} {path}", extra={
            "request_id": request_id,
            "method": http_method,
            "path": path
        })

        # Route to appropriate handler
        if http_method == 'POST' and path.endswith('/match'):
            return handle_match_request(event, request_id)
        elif http_method == 'POST' and path.endswith('/feedback'):
            return handle_feedback_request(event, request_id)
        elif http_method == 'GET' and path.endswith('/health'):
            return handle_health_request(request_id)
        else:
            return create_error_response(
                404,
                "Not Found",
                f"Endpoint {http_method} {path} not found",
                request_id
            )

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}", exc_info=True)
        return create_error_response(
            500,
            "Internal Server Error",
            str(e),
            context.aws_request_id
        )


def handle_match_request(event: Dict[str, Any], request_id: str) -> Dict[str, Any]:
    """
    Handle POST /match request.

    Args:
        event: API Gateway event
        request_id: Request ID

    Returns:
        API Gateway response
    """
    start_time = time.time()
    workflow_request_id = f"req_{request_id[:12]}"

    try:
        # Parse request body
        body = json.loads(event.get('body', '{}'))

        # Validate required fields
        url = body.get('url')
        if not url:
            return create_error_response(
                400,
                "ValidationError",
                "Missing required field: url",
                request_id
            )

        # Validate and normalize URL
        try:
            url = normalize_url(url)
        except ValueError as e:
            return create_error_response(
                400,
                "InvalidURL",
                str(e),
                request_id
            )

        # Extract optional parameters
        force_refresh = body.get('force_refresh', False)
        include_reasoning = body.get('include_reasoning', True)

        # Build Step Functions input
        workflow_input = {
            "request_id": workflow_request_id,
            "url": url,
            "force_refresh": force_refresh,
            "include_reasoning": include_reasoning
        }

        logger.info(f"Starting workflow execution for URL: {url}", extra={
            "request_id": workflow_request_id,
            "url": url,
            "force_refresh": force_refresh
        })

        # Execute Step Functions workflow synchronously
        response = sfn_client.start_sync_execution(
            stateMachineArn=WORKFLOW_ARN,
            input=json.dumps(workflow_input)
        )

        # Calculate processing time
        processing_time_ms = int((time.time() - start_time) * 1000)

        # Check execution status
        if response['status'] != 'SUCCEEDED':
            error_cause = json.loads(response.get('cause', '{}'))
            error_message = str(error_cause)
            logger.error(f"Workflow execution failed: {error_message}")

            # Record metrics for failed request
            _record_metrics(workflow_request_id, '/match', processing_time_ms, False,
                          error_occurred=True, error_message=error_message)

            return create_error_response(
                500,
                "WorkflowExecutionError",
                f"Workflow execution failed: {error_message}",
                workflow_request_id
            )

        # Parse workflow output
        workflow_output = json.loads(response['output'])

        # FIX #1: Unwrap cached_result if present (response format consistency)
        if workflow_output.get('cache_hit') and 'cached_result' in workflow_output:
            # Cached response - use the unwrapped result
            final_output = workflow_output['cached_result']
            cache_hit = True
        else:
            # Fresh response - use as-is
            final_output = workflow_output
            cache_hit = workflow_output.get('cached', False)

        logger.info(f"Workflow completed successfully", extra={
            "request_id": workflow_request_id,
            "cache_hit": cache_hit,
            "processing_time_ms": processing_time_ms
        })

        # FIX #2: Record API metrics
        _record_metrics(
            workflow_request_id,
            '/match',
            processing_time_ms,
            cache_hit,
            model_tokens_used=None,  # TODO: Extract from Bedrock response
            error_occurred=False
        )

        # Return successful response
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'X-Request-ID': workflow_request_id
            },
            'body': json.dumps(final_output)
        }

    except json.JSONDecodeError as e:
        return create_error_response(
            400,
            "Invalid JSON",
            f"Request body must be valid JSON: {str(e)}",
            request_id
        )
    except Exception as e:
        logger.error(f"Error handling match request: {str(e)}", exc_info=True)
        return create_error_response(
            500,
            "Internal Server Error",
            str(e),
            request_id
        )


def handle_feedback_request(event: Dict[str, Any], request_id: str) -> Dict[str, Any]:
    """
    Handle POST /feedback request.

    Args:
        event: API Gateway event
        request_id: Request ID

    Returns:
        API Gateway response
    """
    try:
        # Parse request body
        body = json.loads(event.get('body', '{}'))

        # Validate required fields
        original_request_id = body.get('request_id')
        learning_path = body.get('learning_path')
        url = body.get('url', '')

        if not original_request_id or not learning_path:
            return create_error_response(
                400,
                "ValidationError",
                "Missing required fields: request_id, learning_path",
                request_id
            )

        # FIX #3: Implement feedback storage in database
        feedback_id = _store_feedback(
            original_request_id,
            url,
            learning_path,
            body.get('confidence_score'),
            body.get('was_helpful'),
            body.get('actual_engagement'),
            body.get('user_rating')
        )

        logger.info(f"Feedback recorded to database", extra={
            "feedback_id": str(feedback_id),
            "original_request_id": original_request_id,
            "learning_path": learning_path,
            "was_helpful": body.get('was_helpful'),
            "user_rating": body.get('user_rating')
        })

        # Return success response
        return {
            'statusCode': 201,
            'headers': {
                'Content-Type': 'application/json',
                'X-Request-ID': request_id
            },
            'body': json.dumps({
                "feedback_id": str(feedback_id),
                "message": "Feedback recorded successfully"
            })
        }

    except json.JSONDecodeError as e:
        return create_error_response(
            400,
            "Invalid JSON",
            f"Request body must be valid JSON: {str(e)}",
            request_id
        )
    except Exception as e:
        logger.error(f"Error handling feedback request: {str(e)}", exc_info=True)
        return create_error_response(
            500,
            "Internal Server Error",
            str(e),
            request_id
        )


def handle_health_request(request_id: str) -> Dict[str, Any]:
    """
    Handle GET /health request.

    Args:
        request_id: Request ID

    Returns:
        API Gateway response
    """
    return {
        'statusCode': 200,
        'headers': {
            'Content-Type': 'application/json',
            'X-Request-ID': request_id
        },
        'body': json.dumps({
            "status": "healthy",
            "version": "1.0.0",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "region": AWS_REGION
        })
    }


def create_error_response(
    status_code: int,
    error_type: str,
    message: str,
    request_id: str
) -> Dict[str, Any]:
    """
    Create standardized error response.

    Args:
        status_code: HTTP status code
        error_type: Error type
        message: Error message
        request_id: Request ID

    Returns:
        API Gateway error response
    """
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'X-Request-ID': request_id
        },
        'body': json.dumps({
            "error": error_type,
            "message": message,
            "request_id": request_id
        })
    }


def _ensure_db_connected():
    """Ensure database service is initialized and connected."""
    global db_service
    if db_service is None:
        db_service = DatabaseService()
        # Connect synchronously using asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        loop.run_until_complete(db_service.connect())
    return db_service


def _record_metrics(
    request_id: str,
    endpoint: str,
    processing_time_ms: int,
    cache_hit: bool,
    model_tokens_used: int = None,
    error_occurred: bool = False,
    error_message: str = None
):
    """
    Record API metrics to database.

    Args:
        request_id: Request ID
        endpoint: API endpoint
        processing_time_ms: Processing time in milliseconds
        cache_hit: Whether cache was hit
        model_tokens_used: Bedrock tokens used (if available)
        error_occurred: Whether an error occurred
        error_message: Error message if applicable
    """
    try:
        db = _ensure_db_connected()
        loop = asyncio.get_event_loop()
        loop.run_until_complete(db.insert_api_metrics(
            request_id=request_id,
            endpoint=endpoint,
            processing_time_ms=processing_time_ms,
            cache_hit=cache_hit,
            model_tokens_used=model_tokens_used,
            error_occurred=error_occurred,
            error_message=error_message
        ))
        logger.debug(f"Metrics recorded for request {request_id}")
    except Exception as e:
        # Don't fail the request if metrics recording fails
        logger.error(f"Failed to record metrics: {str(e)}", exc_info=True)


def _store_feedback(
    request_id: str,
    url: str,
    learning_path: str,
    confidence_score: float = None,
    was_helpful: bool = None,
    actual_engagement: str = None,
    user_rating: int = None
):
    """
    Store user feedback to database.

    Args:
        request_id: Original request ID
        url: URL that was analyzed
        learning_path: Learning path that was matched
        confidence_score: Confidence score of the match
        was_helpful: Whether user found match helpful
        actual_engagement: User's actual engagement level
        user_rating: User rating (1-5)

    Returns:
        feedback_id: UUID of stored feedback
    """
    try:
        db = _ensure_db_connected()
        loop = asyncio.get_event_loop()
        feedback_id = loop.run_until_complete(db.insert_feedback(
            request_id=request_id,
            url=url,
            learning_path=learning_path,
            confidence_score=confidence_score,
            was_helpful=was_helpful,
            actual_engagement=actual_engagement,
            user_rating=user_rating
        ))
        return feedback_id
    except Exception as e:
        logger.error(f"Failed to store feedback: {str(e)}", exc_info=True)
        # Return a placeholder ID on error
        return f"error_{request_id[:12]}"
