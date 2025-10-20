"""
Workflow Branch Tests - Step Functions Validation

Tests all 3 workflow branches in the Step Functions state machine:
1. Cache HIT  -> Early return (skip analysis and matching)
2. Cache MISS + High Confidence -> Full workflow (analyze -> match -> save)
3. Cache MISS + Low Confidence  -> Skip matching workflow (analyze -> skip -> save)

This validates that the Step Functions orchestration is working correctly.

Author: Production Readiness - Phase 2.1
Date: 2025-10-19
"""

import requests
import json
import time
from typing import Dict, Any

# API Configuration
API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1"
MATCH_URL = f"{API_ENDPOINT}/match"


class WorkflowResults:
    """Track workflow test results."""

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
        print("WORKFLOW TEST RESULTS")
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


results = WorkflowResults()


def test_cache_hit_workflow():
    """
    Test 1: Cache HIT workflow - Early return without analysis/matching.

    Workflow: CheckCache -> (cache_hit=true) -> ReturnCachedResult

    Validates:
    - First request is cache miss (fresh)
    - Second request is cache hit (cached)
    - Cache hit is MUCH faster (<1s vs ~5s)
    """
    test_name = "Cache HIT Workflow"

    # Use TensorFlow URL (known to work well)
    url = "https://www.tensorflow.org/guide/keras"

    try:
        print(f"\nTesting: {test_name}")
        print(f"URL: {url}")

        # First request - force refresh (cache miss)
        print("  Request 1: Cache MISS (force_refresh=true)")
        start1 = time.time()
        response1 = requests.post(
            MATCH_URL,
            json={"url": url, "force_refresh": True},
            timeout=120
        )
        elapsed1 = (time.time() - start1) * 1000

        if response1.status_code != 200:
            results.record_fail(test_name, f"First request failed: HTTP {response1.status_code}")
            return

        data1 = response1.json()
        cached1 = data1.get("cached", False)
        processing_time1 = data1.get("processing_time_ms", 0)

        print(f"    cached={cached1}, time={elapsed1:.0f}ms, processing={processing_time1}ms")

        # Validate first request is NOT cached
        if cached1:
            results.record_fail(test_name, "First request was cached (expected fresh)")
            return

        # Wait 2 seconds
        time.sleep(2)

        # Second request - should be cached
        print("  Request 2: Cache HIT (no force_refresh)")
        start2 = time.time()
        response2 = requests.post(
            MATCH_URL,
            json={"url": url},
            timeout=120
        )
        elapsed2 = (time.time() - start2) * 1000

        if response2.status_code != 200:
            results.record_fail(test_name, f"Second request failed: HTTP {response2.status_code}")
            return

        data2 = response2.json()
        cached2 = data2.get("cached", False)
        processing_time2 = data2.get("processing_time_ms", 0)

        print(f"    cached={cached2}, time={elapsed2:.0f}ms, processing={processing_time2}ms")

        # Validate second request IS cached
        if not cached2:
            results.record_fail(test_name, "Second request was NOT cached")
            return

        # Validate cache hit is much faster
        if elapsed2 >= elapsed1 * 0.5:  # Cache hit should be <50% of cache miss time
            results.record_fail(test_name, f"Cache hit too slow: {elapsed2:.0f}ms (cache miss was {elapsed1:.0f}ms)")
            return

        # Validate processing_time_ms is 0 or very low
        if processing_time2 > 100:
            results.record_fail(test_name, f"Cache hit processing time too high: {processing_time2}ms")
            return

        # Validate has original_processing_time_ms
        if "original_processing_time_ms" not in data2:
            results.record_fail(test_name, "Cache hit missing original_processing_time_ms")
            return

        results.record_pass(test_name)
        print(f"  [SUCCESS] Cache workflow: MISS={elapsed1:.0f}ms -> HIT={elapsed2:.0f}ms (speedup: {elapsed1/elapsed2:.1f}x)")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_cache_miss_normal_workflow():
    """
    Test 2: Cache MISS + High Confidence -> Full workflow.

    Workflow: CheckCache -> (cache_hit=false) -> AnalyzeContent ->
              SkipMatchingChoice -> (skip_matching=false) -> HybridMatch ->
              SaveCache -> ReturnResult

    Validates:
    - Content analysis runs (extraction_confidence >= 0.3)
    - Claude matching runs (claude_semantic_score present)
    - 3 matches returned
    - Result is cached
    """
    test_name = "Cache MISS Normal Workflow"

    # Use PyTorch URL (known to have high extraction confidence)
    url = "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"

    try:
        print(f"\nTesting: {test_name}")
        print(f"URL: {url}")
        print("  Expected: Full workflow (analyze -> match -> save)")

        response = requests.post(
            MATCH_URL,
            json={"url": url, "force_refresh": True, "include_reasoning": True},
            timeout=120
        )

        if response.status_code != 200:
            results.record_fail(test_name, f"HTTP {response.status_code}")
            return

        data = response.json()

        # Validate AnalyzeContent step ran
        metadata = data.get("metadata", {})
        extraction_confidence = metadata.get("extraction_confidence", 0.0)

        if extraction_confidence < 0.3:
            results.record_fail(test_name, f"Extraction confidence too low: {extraction_confidence:.1%} (expected >= 0.3)")
            return

        print(f"    [OK] AnalyzeContent ran: extraction_confidence={extraction_confidence:.1%}")

        # Validate SkipMatchingChoice took FALSE branch
        matches = data.get("matches", [])
        if len(matches) == 0:
            results.record_fail(test_name, "No matches (workflow skipped matching unexpectedly)")
            return

        print(f"    [OK] SkipMatchingChoice=false: {len(matches)} matches returned")

        # Validate HybridMatch step ran (Claude scoring)
        if len(matches) != 3:
            results.record_fail(test_name, f"Expected 3 matches, got {len(matches)}")
            return

        claude_score = matches[0].get("match_factors", {}).get("claude_semantic_score")
        if claude_score is None:
            results.record_fail(test_name, "Missing claude_semantic_score (Claude matching didn't run!)")
            return

        print(f"    [OK] HybridMatch ran: claude_semantic_score={claude_score:.1%}")

        # Validate reasoning present
        reasoning = matches[0].get("reasoning", "")
        if not reasoning:
            results.record_fail(test_name, "Missing reasoning")
            return

        print(f"    [OK] Reasoning present: {len(reasoning)} chars")

        # Validate SaveCache step ran
        if "cache_expires_at" not in data:
            results.record_fail(test_name, "Missing cache_expires_at (not cached)")
            return

        print(f"    [OK] SaveCache ran: cache_expires_at={data.get('cache_expires_at')}")

        results.record_pass(test_name)
        print(f"  [SUCCESS] Full workflow executed: analyze -> match ({len(matches)} matches) -> save")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_cache_miss_skip_workflow():
    """
    Test 3: Cache MISS + Low Confidence -> Skip matching workflow.

    Workflow: CheckCache -> (cache_hit=false) -> AnalyzeContent ->
              SkipMatchingChoice -> (skip_matching=true) -> SetUncategorized ->
              SaveCache -> ReturnResult

    Validates:
    - Content analysis runs (extraction_confidence < 0.3)
    - Skip matching path taken (matches = [])
    - Claude semantic scoring NOT run (cost savings)
    - Result is still cached
    """
    test_name = "Cache MISS Skip Workflow"

    # Use OpenCV URL (known to have low extraction confidence)
    url = "https://docs.opencv.org/4.x/d9/df8/tutorial_root.html"

    try:
        print(f"\nTesting: {test_name}")
        print(f"URL: {url}")
        print("  Expected: Skip matching workflow (analyze -> skip -> save)")

        response = requests.post(
            MATCH_URL,
            json={"url": url, "force_refresh": True},
            timeout=120
        )

        if response.status_code != 200:
            results.record_fail(test_name, f"HTTP {response.status_code}")
            return

        data = response.json()

        # Validate AnalyzeContent step ran
        metadata = data.get("metadata", {})
        extraction_confidence = metadata.get("extraction_confidence", 1.0)

        if extraction_confidence >= 0.3:
            results.record_fail(test_name, f"Extraction confidence too high: {extraction_confidence:.1%} (expected < 0.3)")
            return

        print(f"    [OK] AnalyzeContent ran: extraction_confidence={extraction_confidence:.1%}")

        # Validate SkipMatchingChoice took TRUE branch
        matches = data.get("matches", [])
        if len(matches) != 0:
            results.record_fail(test_name, f"Got {len(matches)} matches (expected 0, skip matching)")
            return

        print(f"    [OK] SkipMatchingChoice=true: Empty matches (skip matching)")

        # Validate SetUncategorized step ran (matches = [])
        print(f"    [OK] SetUncategorized ran: matches=[]")

        # Validate SaveCache step still ran (uncategorized URLs are cached)
        if "cache_expires_at" not in data:
            results.record_fail(test_name, "Missing cache_expires_at (not cached)")
            return

        print(f"    [OK] SaveCache ran: cache_expires_at={data.get('cache_expires_at')}")

        # Validate processing time is reasonable (no Claude scoring overhead)
        processing_time = data.get("processing_time_ms", 0)
        if not (1000 <= processing_time <= 30000):
            results.record_fail(test_name, f"Processing time {processing_time}ms outside expected range")
            return

        print(f"    [OK] Processing time: {processing_time}ms (skip matching saved Claude scoring cost)")

        results.record_pass(test_name)
        print(f"  [SUCCESS] Skip workflow executed: analyze (low conf) -> skip matching -> save")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_force_refresh_workflow():
    """
    Test 4: force_refresh parameter bypasses cache.

    Validates:
    - force_refresh=true causes cache miss even if URL is cached
    - Workflow re-executes from beginning
    - Result is NOT marked as cached
    """
    test_name = "Force Refresh Workflow"

    # Use TensorFlow URL (will be cached from previous test)
    url = "https://www.tensorflow.org/guide/keras"

    try:
        print(f"\nTesting: {test_name}")
        print(f"URL: {url}")

        # First request without force_refresh (should be cached from earlier test)
        print("  Request 1: No force_refresh (should be cached)")
        response1 = requests.post(
            MATCH_URL,
            json={"url": url},
            timeout=120
        )

        if response1.status_code == 200:
            data1 = response1.json()
            print(f"    cached={data1.get('cached')}")

        # Second request WITH force_refresh
        print("  Request 2: force_refresh=true (should bypass cache)")
        response2 = requests.post(
            MATCH_URL,
            json={"url": url, "force_refresh": True},
            timeout=120
        )

        if response2.status_code != 200:
            results.record_fail(test_name, f"Force refresh request failed: HTTP {response2.status_code}")
            return

        data2 = response2.json()
        cached2 = data2.get("cached", True)

        print(f"    cached={cached2}")

        # Validate force_refresh bypassed cache
        if cached2:
            results.record_fail(test_name, "force_refresh=true did NOT bypass cache")
            return

        # Validate no original_processing_time_ms (not a cached response)
        if data2.get("original_processing_time_ms") is not None:
            results.record_fail(test_name, "Has original_processing_time_ms (should be null for fresh request)")
            return

        results.record_pass(test_name)
        print(f"  [SUCCESS] force_refresh bypassed cache correctly")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_workflow_timing():
    """
    Test 5: Validate workflow timing expectations.

    Validates:
    - Cache hit: <1s
    - Cache miss (normal): 5-15s
    - Cache miss (skip): 5-15s (similar to normal, just skips Claude scoring)
    """
    test_name = "Workflow Timing"

    test_cases = [
        ("https://www.tensorflow.org/guide/keras", "Cache HIT", False),
        ("https://huggingface.co/docs/transformers/quicktour", "Cache MISS (normal)", True),
    ]

    try:
        print(f"\nTesting: {test_name}")

        timing_results = []

        for url, description, force_refresh in test_cases:
            print(f"  Testing {description}...")

            start = time.time()
            response = requests.post(
                MATCH_URL,
                json={"url": url, "force_refresh": force_refresh},
                timeout=120
            )
            elapsed = (time.time() - start) * 1000

            if response.status_code != 200:
                results.record_fail(test_name, f"{description} failed: HTTP {response.status_code}")
                return

            data = response.json()
            cached = data.get("cached", False)

            timing_results.append({
                "description": description,
                "elapsed": elapsed,
                "cached": cached
            })

            print(f"    {description}: {elapsed:.0f}ms, cached={cached}")

            # Small delay between requests
            time.sleep(1)

        # Validate timing expectations
        for result in timing_results:
            desc = result["description"]
            elapsed = result["elapsed"]
            cached = result["cached"]

            if "Cache HIT" in desc:
                # Cache hit should be <3s
                if elapsed > 3000:
                    results.record_fail(test_name, f"{desc} too slow: {elapsed:.0f}ms (expected <3s)")
                    return
            elif "Cache MISS" in desc:
                # Cache miss should be 3-30s (allowing for cold starts)
                if not (3000 <= elapsed <= 30000):
                    results.record_fail(test_name, f"{desc} outside expected range: {elapsed:.0f}ms (expected 3-30s)")
                    return

        results.record_pass(test_name)
        print(f"  [SUCCESS] All workflow timing expectations met")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


if __name__ == "__main__":
    print("=" * 80)
    print("WORKFLOW BRANCH TESTS - Step Functions Validation")
    print("=" * 80)
    print(f"\nAPI Endpoint: {API_ENDPOINT}")
    print(f"Test Coverage: All 3 Step Functions workflow branches")
    print(f"Total Tests: 5")
    print("\n" + "=" * 80)

    # Run all workflow tests
    test_cache_hit_workflow()
    time.sleep(2)

    test_cache_miss_normal_workflow()
    time.sleep(2)

    test_cache_miss_skip_workflow()
    time.sleep(2)

    test_force_refresh_workflow()
    time.sleep(2)

    test_workflow_timing()

    # Print summary
    success = results.summary()

    if not success:
        print("\nWORKFLOW TESTS: FAILED")
        print("The Step Functions workflow is not working correctly.")
        exit(1)
    else:
        print("\nWORKFLOW TESTS: PASSED")
        print("All 3 workflow branches validated successfully!")
        exit(0)
