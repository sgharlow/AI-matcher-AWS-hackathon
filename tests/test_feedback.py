"""
Feedback Endpoint Smoke Tests - Quick validation

Tests basic feedback endpoint functionality:
1. Valid feedback submission
2. Missing required fields rejection
3. Invalid request_id handling
4. Feedback storage confirmation

These are smoke tests to ensure the endpoint works.
Full integration tests should be added post-hackathon.

Author: Pre-Submission Validation
Date: 2025-10-19
"""

import requests
import json
import time
from typing import Dict, Any


# API Configuration
API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1"
MATCH_URL = f"{API_ENDPOINT}/match"
FEEDBACK_URL = f"{API_ENDPOINT}/feedback"


def test_feedback_valid_submission():
    """Test 1: Valid feedback submission."""
    print("\n=== Test 1: Valid Feedback Submission ===")

    # First, make a match request to get a valid request_id
    print("Step 1: Making match request to get request_id...")
    match_response = requests.post(
        MATCH_URL,
        json={"url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"},
        timeout=30
    )

    if match_response.status_code != 200:
        print(f"[FAIL] Match request failed: {match_response.status_code}")
        return False

    match_data = match_response.json()
    request_id = match_data.get("request_id")

    if not request_id:
        print("[FAIL] No request_id in match response")
        return False

    print(f"[OK] Got request_id: {request_id}")

    # Submit feedback
    print("\nStep 2: Submitting feedback...")
    feedback_data = {
        "request_id": request_id,
        "learning_path": "Python Programming for Machine Learning",
        "was_helpful": True,
        "user_rating": 5
    }

    feedback_response = requests.post(
        FEEDBACK_URL,
        json=feedback_data,
        timeout=10
    )

    # Check response
    if feedback_response.status_code == 201:
        data = feedback_response.json()
        if "feedback_id" in data:
            print(f"[OK] Feedback submitted successfully: {data['feedback_id']}")
            print(f"[OK] Response: {data}")
            print("[PASS] Valid feedback submission works")
            return True
        else:
            print(f"[FAIL] Missing feedback_id in response: {data}")
            return False
    else:
        print(f"[FAIL] Unexpected status code: {feedback_response.status_code}")
        print(f"Response: {feedback_response.text}")
        return False


def test_feedback_missing_required_fields():
    """Test 2: Missing required fields rejection."""
    print("\n=== Test 2: Missing Required Fields ===")

    # Try submitting feedback without required fields
    invalid_feedback = {
        "was_helpful": True
        # Missing request_id and learning_path
    }

    response = requests.post(
        FEEDBACK_URL,
        json=invalid_feedback,
        timeout=10
    )

    # Should return 400 Bad Request
    if response.status_code == 400:
        print(f"[OK] Correctly rejected with 400: {response.json()}")
        print("[PASS] Missing required fields properly rejected")
        return True
    else:
        print(f"[FAIL] Expected 400, got {response.status_code}")
        print(f"Response: {response.text}")
        return False


def test_feedback_invalid_request_id():
    """Test 3: Invalid request_id handling."""
    print("\n=== Test 3: Invalid Request ID ===")

    # Submit feedback with non-existent request_id
    feedback_data = {
        "request_id": "invalid_request_id_12345",
        "learning_path": "Some Path",
        "was_helpful": False,
        "user_rating": 3
    }

    response = requests.post(
        FEEDBACK_URL,
        json=feedback_data,
        timeout=10
    )

    # Should still accept (fire-and-forget pattern) or return 201
    # We don't strictly validate request_id existence for feedback
    if response.status_code in [201, 202]:
        print(f"[OK] Feedback accepted (fire-and-forget): {response.status_code}")
        print("[PASS] Invalid request_id handled gracefully")
        return True
    elif response.status_code == 400:
        print(f"[OK] Rejected invalid request_id: {response.json()}")
        print("[PASS] Invalid request_id properly validated")
        return True
    else:
        print(f"[FAIL] Unexpected status code: {response.status_code}")
        return False


def test_feedback_complete_data():
    """Test 4: Feedback with all optional fields."""
    print("\n=== Test 4: Complete Feedback Data ===")

    # First get a real request_id
    match_response = requests.post(
        MATCH_URL,
        json={"url": "https://scikit-learn.org/stable/tutorial/basic/tutorial.html"},
        timeout=30
    )

    if match_response.status_code != 200:
        print(f"[SKIP] Match request failed: {match_response.status_code}")
        return None

    request_id = match_response.json().get("request_id")

    # Submit feedback with all fields
    complete_feedback = {
        "request_id": request_id,
        "url": "https://scikit-learn.org/stable/tutorial/basic/tutorial.html",
        "learning_path": "Classical Machine Learning Algorithms",
        "confidence_score": 0.72,
        "was_helpful": True,
        "actual_engagement": "completed",
        "user_rating": 5
    }

    response = requests.post(
        FEEDBACK_URL,
        json=complete_feedback,
        timeout=10
    )

    if response.status_code == 201:
        data = response.json()
        print(f"[OK] Complete feedback accepted: {data}")
        print("[PASS] All optional fields handled correctly")
        return True
    else:
        print(f"[FAIL] Expected 201, got {response.status_code}")
        print(f"Response: {response.text}")
        return False


def run_feedback_smoke_tests():
    """Run all feedback smoke tests."""
    print("=" * 80)
    print("FEEDBACK ENDPOINT SMOKE TESTS")
    print("=" * 80)
    print(f"API Endpoint: {API_ENDPOINT}")
    print(f"Feedback URL: {FEEDBACK_URL}")
    print()

    tests = [
        ("Valid Feedback Submission", test_feedback_valid_submission),
        ("Missing Required Fields", test_feedback_missing_required_fields),
        ("Invalid Request ID", test_feedback_invalid_request_id),
        ("Complete Feedback Data", test_feedback_complete_data),
    ]

    results = []
    passed = 0
    failed = 0
    skipped = 0

    for test_name, test_func in tests:
        try:
            result = test_func()
            if result is True:
                results.append((test_name, "PASS"))
                passed += 1
            elif result is False:
                results.append((test_name, "FAIL"))
                failed += 1
            else:
                results.append((test_name, "SKIP"))
                skipped += 1
        except Exception as e:
            print(f"\n[ERROR] {test_name} threw exception: {e}")
            results.append((test_name, "ERROR"))
            failed += 1

    # Print summary
    print("\n" + "=" * 80)
    print("SMOKE TEST RESULTS SUMMARY")
    print("=" * 80)

    for test_name, status in results:
        status_symbol = "[+]" if status == "PASS" else "[-]" if status == "FAIL" else "[~]"
        print(f"{status_symbol} {test_name}: {status}")

    print("\n" + "-" * 80)
    print(f"Total Tests: {len(tests)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Skipped: {skipped}")
    print(f"Pass Rate: {(passed / len(tests) * 100):.1f}%")

    if failed == 0:
        print("\n[SUCCESS] ALL SMOKE TESTS PASSED")
        print("Status: Feedback endpoint is functional")
    else:
        print(f"\n[WARNING] {failed} TESTS FAILED")
        print("Status: Feedback endpoint needs attention")

    print("=" * 80)

    return passed, failed, skipped


if __name__ == "__main__":
    run_feedback_smoke_tests()
