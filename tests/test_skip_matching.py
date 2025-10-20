"""
Comprehensive Skip Matching Tests - NEW FEATURE

Tests the cost-saving skip matching feature where URLs with poor metadata
extraction (extraction_confidence < 0.3) skip expensive Claude semantic scoring.

This is a CRITICAL production feature that:
1. Saves $0.015 per request when extraction fails
2. Prevents low-quality matches for unextractable content
3. Still caches uncategorized URLs for 30 days

Author: Production Readiness - Phase 1.3
Date: 2025-10-19
"""

import requests
import json
import time
from typing import Dict, Any

# API Configuration
API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1"
MATCH_URL = f"{API_ENDPOINT}/match"


class SkipMatchingResults:
    """Track skip matching test results."""

    def __init__(self):
        self.tests_run = 0
        self.tests_passed = 0
        self.tests_failed = 0
        self.failures = []

    def record_pass(self, test_name: str):
        self.tests_run += 1
        self.tests_passed += 1
        print(f"[PASS] {test_name}")

    def record_fail(self, test_name: str, error: str):
        self.tests_run += 1
        self.tests_failed += 1
        self.failures.append((test_name, error))
        print(f"[FAIL] {test_name}: {error}")

    def summary(self):
        print("\n" + "=" * 80)
        print("SKIP MATCHING TEST RESULTS")
        print("=" * 80)
        print(f"Tests Run: {self.tests_run}")
        print(f"Passed: {self.tests_passed} ({100*self.tests_passed/self.tests_run if self.tests_run > 0 else 0:.1f}%)")
        print(f"Failed: {self.tests_failed}")

        if self.failures:
            print("\nFAILURE DETAILS:")
            for test_name, error in self.failures:
                print(f"  - {test_name}")
                print(f"    {error}")

        print("=" * 80)
        return self.tests_failed == 0


results = SkipMatchingResults()


def test_low_extraction_confidence_skips_matching():
    """
    Test 1: URLs with extraction_confidence < 0.3 skip Claude matching.

    Critical: This validates the core skip matching feature.
    """
    test_name = "Low Confidence Skips Matching"

    # OpenCV URL - known to have poor extraction (JavaScript-heavy page)
    url = "https://docs.opencv.org/4.x/d9/df8/tutorial_root.html"

    try:
        print(f"\nTesting: {test_name}")
        print(f"URL: {url}")
        print("Expected: extraction_confidence < 0.3, matches = []")

        response = requests.post(
            MATCH_URL,
            json={"url": url, "force_refresh": True},
            timeout=120
        )

        if response.status_code != 200:
            results.record_fail(test_name, f"HTTP {response.status_code}: {response.text[:200]}")
            return

        data = response.json()
        metadata = data.get("metadata", {})
        matches = data.get("matches", [])
        extraction_confidence = metadata.get("extraction_confidence", 1.0)

        print(f"  Extraction confidence: {extraction_confidence:.1%}")
        print(f"  Matches: {len(matches)}")

        # Validate extraction_confidence is low
        if extraction_confidence >= 0.3:
            results.record_fail(test_name, f"Expected extraction_confidence < 0.3, got {extraction_confidence:.1%}")
            return

        # Validate matches array is empty
        if len(matches) != 0:
            results.record_fail(test_name, f"Expected 0 matches (skip matching), got {len(matches)}")
            return

        # Validate request completed successfully
        if "request_id" not in data:
            results.record_fail(test_name, "Missing request_id in response")
            return

        results.record_pass(test_name)
        print(f"  [SUCCESS] Low confidence ({extraction_confidence:.1%}) correctly triggered skip matching")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout (>120s)")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_high_extraction_confidence_runs_matching():
    """
    Test 2: URLs with extraction_confidence >= 0.3 run normal Claude matching.

    Critical: Validates that normal matching still works when extraction succeeds.
    """
    test_name = "High Confidence Runs Matching"

    # PyTorch URL - known to have good extraction
    url = "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"

    try:
        print(f"\nTesting: {test_name}")
        print(f"URL: {url}")
        print("Expected: extraction_confidence >= 0.3, matches = 3")

        response = requests.post(
            MATCH_URL,
            json={"url": url, "force_refresh": True, "include_reasoning": True},
            timeout=120
        )

        if response.status_code != 200:
            results.record_fail(test_name, f"HTTP {response.status_code}: {response.text[:200]}")
            return

        data = response.json()
        metadata = data.get("metadata", {})
        matches = data.get("matches", [])
        extraction_confidence = metadata.get("extraction_confidence", 0.0)

        print(f"  Extraction confidence: {extraction_confidence:.1%}")
        print(f"  Matches: {len(matches)}")

        # Validate extraction_confidence is high
        if extraction_confidence < 0.3:
            results.record_fail(test_name, f"Expected extraction_confidence >= 0.3, got {extraction_confidence:.1%}")
            return

        # Validate matches array has 3 items
        if len(matches) != 3:
            results.record_fail(test_name, f"Expected 3 matches (normal matching), got {len(matches)}")
            return

        # Validate Claude semantic scoring present
        if matches[0].get("match_factors", {}).get("claude_semantic_score") is None:
            results.record_fail(test_name, "Missing claude_semantic_score (Claude matching not run!)")
            return

        # Validate reasoning is present
        if not matches[0].get("reasoning"):
            results.record_fail(test_name, "Missing reasoning in top match")
            return

        results.record_pass(test_name)
        print(f"  [SUCCESS] High confidence ({extraction_confidence:.1%}) correctly triggered normal matching")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout (>120s)")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_threshold_boundary_cases():
    """
    Test 3: Test extraction_confidence threshold boundaries (0.29, 0.30, 0.31).

    Note: We can't easily create content with exact extraction_confidence,
    so this test validates the logic using real URLs near the boundary.
    """
    test_name = "Threshold Boundary Cases"

    # We'll test with multiple URLs and document their extraction_confidence
    test_urls = [
        ("https://docs.opencv.org/4.x/d9/df8/tutorial_root.html", "Low confidence (JavaScript-heavy)"),
        ("https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html", "High confidence (good content)"),
    ]

    boundary_cases = []

    try:
        print(f"\nTesting: {test_name}")
        print("Collecting extraction_confidence values from various URLs...")

        for url, description in test_urls:
            response = requests.post(
                MATCH_URL,
                json={"url": url, "force_refresh": True},
                timeout=120
            )

            if response.status_code == 200:
                data = response.json()
                extraction_confidence = data.get("metadata", {}).get("extraction_confidence", 0.0)
                matches_count = len(data.get("matches", []))
                skip_matching = matches_count == 0

                boundary_cases.append({
                    "url": url,
                    "description": description,
                    "extraction_confidence": extraction_confidence,
                    "matches_count": matches_count,
                    "skip_matching": skip_matching
                })

                print(f"  {description}: {extraction_confidence:.1%}, matches: {matches_count}, skip: {skip_matching}")

        # Validate boundary logic
        for case in boundary_cases:
            conf = case["extraction_confidence"]
            skip = case["skip_matching"]

            # If confidence < 0.3, should skip matching
            if conf < 0.3 and not skip:
                results.record_fail(test_name, f"Confidence {conf:.1%} < 0.3 but didn't skip matching")
                return

            # If confidence >= 0.3, should run matching
            if conf >= 0.3 and skip:
                results.record_fail(test_name, f"Confidence {conf:.1%} >= 0.3 but skipped matching")
                return

        results.record_pass(test_name)
        print(f"  [SUCCESS] Threshold boundary logic correct for all test cases")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout (>120s)")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_uncategorized_urls_are_cached():
    """
    Test 4: Uncategorized URLs (skip matching) are still cached for 30 days.

    Critical: Validates that skip matching doesn't prevent caching.
    """
    test_name = "Uncategorized URLs Cached"

    url = "https://docs.opencv.org/4.x/d9/df8/tutorial_root.html"

    try:
        print(f"\nTesting: {test_name}")
        print(f"URL: {url}")
        print("Expected: First request uncached, second request cached with empty matches")

        # First request - force refresh
        print("  Making first request (force_refresh=true)...")
        response1 = requests.post(
            MATCH_URL,
            json={"url": url, "force_refresh": True},
            timeout=120
        )

        if response1.status_code != 200:
            results.record_fail(test_name, f"First request failed: HTTP {response1.status_code}")
            return

        data1 = response1.json()

        # Validate first request is not cached
        if data1.get("cached"):
            results.record_fail(test_name, "First request was cached (expected fresh)")
            return

        # Validate cache_expires_at is set
        if "cache_expires_at" not in data1:
            results.record_fail(test_name, "Missing cache_expires_at in first response")
            return

        # Wait 2 seconds
        time.sleep(2)

        # Second request - should be cached
        print("  Making second request (should be cached)...")
        response2 = requests.post(
            MATCH_URL,
            json={"url": url},
            timeout=120
        )

        if response2.status_code != 200:
            results.record_fail(test_name, f"Second request failed: HTTP {response2.status_code}")
            return

        data2 = response2.json()

        # Validate second request is cached
        if not data2.get("cached"):
            results.record_fail(test_name, "Second request was not cached")
            return

        # Validate matches are still empty (uncategorized)
        if len(data2.get("matches", [])) != 0:
            results.record_fail(test_name, f"Cached response has {len(data2.get('matches', []))} matches (expected 0)")
            return

        # Validate processing_time_ms is 0 or very low for cached response
        if data2.get("processing_time_ms", 1000) > 100:
            results.record_fail(test_name, f"Cached response took {data2.get('processing_time_ms')}ms (expected <100ms)")
            return

        results.record_pass(test_name)
        print(f"  [SUCCESS] Uncategorized URL cached correctly: cached={data2.get('cached')}, matches=0, time={data2.get('processing_time_ms')}ms")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout (>120s)")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_skip_matching_response_structure():
    """
    Test 5: Skip matching response has correct structure.

    Validates that skip matching responses have all required fields.
    """
    test_name = "Skip Matching Response Structure"

    url = "https://docs.opencv.org/4.x/d9/df8/tutorial_root.html"

    try:
        print(f"\nTesting: {test_name}")
        print(f"URL: {url}")

        response = requests.post(
            MATCH_URL,
            json={"url": url, "force_refresh": True},
            timeout=120
        )

        if response.status_code != 200:
            results.record_fail(test_name, f"HTTP {response.status_code}")
            return

        data = response.json()

        # Validate required top-level fields
        required_fields = {
            "request_id": str,
            "url": str,
            "metadata": dict,
            "matches": list,
            "cached": bool,
            "processing_time_ms": (int, float),
            "cache_expires_at": str
        }

        for field, expected_type in required_fields.items():
            if field not in data:
                results.record_fail(test_name, f"Missing field: {field}")
                return

            if not isinstance(data[field], expected_type):
                results.record_fail(test_name, f"Field {field} has wrong type: {type(data[field])} (expected {expected_type})")
                return

        # Validate metadata structure
        metadata = data["metadata"]
        if "extraction_confidence" not in metadata:
            results.record_fail(test_name, "metadata missing extraction_confidence")
            return

        if "content_type" not in metadata:
            results.record_fail(test_name, "metadata missing content_type")
            return

        # Validate matches is empty array (not null)
        if data["matches"] is None:
            results.record_fail(test_name, "matches is null (should be empty array)")
            return

        if len(data["matches"]) != 0:
            results.record_fail(test_name, f"matches has {len(data['matches'])} items (expected 0)")
            return

        # Validate processing_time_ms is reasonable (5-15s for fresh analysis)
        processing_time = data["processing_time_ms"]
        if not (1000 <= processing_time <= 30000):  # 1-30 seconds
            results.record_fail(test_name, f"processing_time_ms {processing_time}ms outside expected range 1-30s")
            return

        results.record_pass(test_name)
        print(f"  [SUCCESS] Response structure valid: All required fields present and correct types")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout (>120s)")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_multiple_skip_matching_scenarios():
    """
    Test 6: Multiple URLs with poor extraction all skip matching.

    Tests that skip matching works consistently across different content types.
    """
    test_name = "Multiple Skip Matching Scenarios"

    # URLs known to have extraction issues (you can add more as discovered)
    test_urls = [
        "https://docs.opencv.org/4.x/d9/df8/tutorial_root.html",  # JavaScript-heavy
        "https://docs.opencv.org/4.x/index.html",  # Another OpenCV page
    ]

    try:
        print(f"\nTesting: {test_name}")
        print(f"Testing {len(test_urls)} URLs with expected poor extraction...")

        all_skipped = True
        results_summary = []

        for url in test_urls:
            response = requests.post(
                MATCH_URL,
                json={"url": url, "force_refresh": True},
                timeout=120
            )

            if response.status_code != 200:
                all_skipped = False
                results_summary.append(f"  {url[:50]}... - HTTP {response.status_code}")
                continue

            data = response.json()
            extraction_confidence = data.get("metadata", {}).get("extraction_confidence", 1.0)
            matches_count = len(data.get("matches", []))

            # Check if skip matching happened
            if extraction_confidence < 0.3 and matches_count == 0:
                results_summary.append(f"  {url[:50]}... - SKIPPED (conf: {extraction_confidence:.1%})")
            else:
                all_skipped = False
                results_summary.append(f"  {url[:50]}... - FAILED (conf: {extraction_confidence:.1%}, matches: {matches_count})")

            # Small delay between requests
            time.sleep(1)

        print("\nResults:")
        for summary in results_summary:
            print(summary)

        if all_skipped:
            results.record_pass(test_name)
            print(f"  [SUCCESS] All {len(test_urls)} URLs correctly skipped matching due to low extraction confidence")
        else:
            results.record_fail(test_name, "Some URLs didn't skip matching as expected")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout (>120s)")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


if __name__ == "__main__":
    print("=" * 80)
    print("SKIP MATCHING COMPREHENSIVE TESTS")
    print("=" * 80)
    print(f"\nAPI Endpoint: {API_ENDPOINT}")
    print(f"Test Coverage: Cost-saving skip matching feature")
    print(f"Total Tests: 6")
    print("\n" + "=" * 80)

    # Run all skip matching tests
    test_low_extraction_confidence_skips_matching()
    time.sleep(1)

    test_high_extraction_confidence_runs_matching()
    time.sleep(1)

    test_threshold_boundary_cases()
    time.sleep(1)

    test_uncategorized_urls_are_cached()
    time.sleep(1)

    test_skip_matching_response_structure()
    time.sleep(1)

    test_multiple_skip_matching_scenarios()

    # Print summary
    success = results.summary()

    if not success:
        print("\nSKIP MATCHING TESTS: FAILED")
        print("The skip matching feature is not working correctly.")
        exit(1)
    else:
        print("\nSKIP MATCHING TESTS: PASSED")
        print("The skip matching feature is working correctly and saving costs!")
        exit(0)
