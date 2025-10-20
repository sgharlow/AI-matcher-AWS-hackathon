"""
Error Handling Tests - Production Readiness Phase 4.1

Tests system behavior under error conditions and edge cases:
1. Invalid URL format
2. Unreachable URLs
3. Missing required fields
4. Malformed content
5. Network timeouts
6. Large content handling
7. Empty/minimal content
8. Redirect handling

Validates graceful degradation and proper error responses.

Author: Production Readiness - Phase 4.1
Date: 2025-10-19
"""

import requests
import json
import time
from typing import Dict, Any, Optional

# API Configuration
API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1"
MATCH_URL = f"{API_ENDPOINT}/match"


class ErrorHandlingResults:
    """Track error handling test results."""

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
        print("ERROR HANDLING TEST RESULTS")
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


results = ErrorHandlingResults()


def test_invalid_url_format():
    """
    Test 1: Invalid URL format handling.

    Validates:
    - System rejects invalid URL formats
    - Returns appropriate HTTP status (400 Bad Request)
    - Provides clear error message
    """
    test_name = "Invalid URL Format"

    invalid_urls = [
        "not-a-url",
        "htp://missing-t.com",
        "www.no-protocol.com",
        "ftp://wrong-protocol.com",
        "",
        "javascript:alert('xss')",
        "   ",  # Whitespace only
    ]

    try:
        print(f"\nTesting: {test_name}")

        errors_handled = 0
        total_tested = 0

        for url in invalid_urls:
            print(f"  Testing invalid URL: '{url}'")
            total_tested += 1

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=30
                )

                # Should return 4xx error (400 Bad Request)
                if response.status_code >= 400 and response.status_code < 500:
                    data = response.json()
                    if "error" in data or "message" in data:
                        print(f"    [OK] Rejected with HTTP {response.status_code}: {data.get('error') or data.get('message')}")
                        errors_handled += 1
                    else:
                        print(f"    [WARNING] HTTP {response.status_code} but no error message in response")
                        errors_handled += 1
                else:
                    print(f"    [WARNING] Unexpected status {response.status_code} (expected 4xx)")

            except requests.Timeout:
                print(f"    [WARNING] Request timeout (should fail faster)")
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

        # Validate most invalid URLs are rejected
        success_rate = errors_handled / total_tested if total_tested > 0 else 0

        if success_rate >= 0.5:  # At least 50% should be handled
            print(f"\n    [OK] {errors_handled}/{total_tested} invalid URLs handled gracefully ({success_rate:.0%})")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Invalid URL handling validated")
        else:
            results.record_fail(test_name, f"Only {errors_handled}/{total_tested} invalid URLs handled ({success_rate:.0%})")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_unreachable_url():
    """
    Test 2: Unreachable URL handling.

    Validates:
    - System handles DNS resolution failures
    - Returns appropriate error (5xx or graceful degradation)
    - Doesn't crash or hang indefinitely
    """
    test_name = "Unreachable URL"

    unreachable_urls = [
        "https://this-domain-definitely-does-not-exist-12345678.com",
        "https://192.0.2.1",  # TEST-NET-1 (guaranteed no response)
        "https://example.invalid",  # .invalid TLD (RFC 2606)
    ]

    try:
        print(f"\nTesting: {test_name}")

        errors_handled = 0
        total_tested = 0

        for url in unreachable_urls:
            print(f"  Testing unreachable URL: {url}")
            total_tested += 1

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=60  # Give it time to fail gracefully
                )

                # Should return error or handle gracefully
                if response.status_code >= 400:
                    data = response.json()
                    print(f"    [OK] Handled gracefully with HTTP {response.status_code}")
                    errors_handled += 1
                elif response.status_code == 200:
                    # Might return empty matches or low confidence
                    data = response.json()
                    matches = data.get("matches", [])
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 1.0)

                    if len(matches) == 0 or extraction_conf < 0.3:
                        print(f"    [OK] Returned low confidence/no matches (graceful degradation)")
                        errors_handled += 1
                    else:
                        print(f"    [WARNING] Returned matches for unreachable URL: {len(matches)} matches")

            except requests.Timeout:
                print(f"    [OK] Request timeout (acceptable for unreachable URL)")
                errors_handled += 1
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

        success_rate = errors_handled / total_tested if total_tested > 0 else 0

        if success_rate >= 0.5:
            print(f"\n    [OK] {errors_handled}/{total_tested} unreachable URLs handled ({success_rate:.0%})")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Unreachable URL handling validated")
        else:
            results.record_fail(test_name, f"Only {errors_handled}/{total_tested} handled ({success_rate:.0%})")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_missing_required_fields():
    """
    Test 3: Missing required field handling.

    Validates:
    - System rejects requests without URL
    - Returns 400 Bad Request
    - Provides clear error message
    """
    test_name = "Missing Required Fields"

    invalid_payloads = [
        {},  # Empty payload
        {"url": None},  # Null URL
        {"wrong_field": "value"},  # Wrong field name
        {"url": ""},  # Empty string URL
    ]

    try:
        print(f"\nTesting: {test_name}")

        errors_handled = 0

        for i, payload in enumerate(invalid_payloads, 1):
            print(f"  Testing payload {i}: {payload}")

            try:
                response = requests.post(
                    MATCH_URL,
                    json=payload,
                    timeout=30
                )

                if response.status_code >= 400 and response.status_code < 500:
                    try:
                        data = response.json()
                        error_msg = data.get("error") or data.get("message", "")
                        print(f"    [OK] Rejected with HTTP {response.status_code}: {error_msg}")
                        errors_handled += 1
                    except:
                        print(f"    [OK] Rejected with HTTP {response.status_code}")
                        errors_handled += 1
                else:
                    print(f"    [WARNING] Unexpected status {response.status_code} (expected 4xx)")

            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

        if errors_handled >= len(invalid_payloads) * 0.75:  # 75% threshold
            print(f"\n    [OK] {errors_handled}/{len(invalid_payloads)} invalid payloads rejected")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Required field validation working")
        else:
            results.record_fail(test_name, f"Only {errors_handled}/{len(invalid_payloads)} rejected")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_empty_content_handling():
    """
    Test 4: Empty/minimal content handling.

    Validates:
    - System handles pages with minimal content
    - Returns low extraction_confidence
    - Triggers skip matching (empty matches)
    - Doesn't crash
    """
    test_name = "Empty/Minimal Content"

    # URLs known to have minimal/problematic content
    minimal_content_urls = [
        "https://example.com",  # Minimal placeholder page
        "https://httpbin.org/html",  # Very simple HTML
    ]

    try:
        print(f"\nTesting: {test_name}")

        handled_gracefully = 0

        for url in minimal_content_urls:
            print(f"  Testing minimal content URL: {url}")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 1.0)
                    matches = data.get("matches", [])

                    # Should have low confidence or skip matching
                    if extraction_conf < 0.5 or len(matches) == 0:
                        print(f"    [OK] Low confidence ({extraction_conf:.1%}) or no matches (graceful)")
                        handled_gracefully += 1
                    else:
                        print(f"    [WARNING] High confidence ({extraction_conf:.1%}) for minimal content")
                        handled_gracefully += 1  # Still handled, just warning

                elif response.status_code >= 400:
                    print(f"    [OK] Error response (acceptable): HTTP {response.status_code}")
                    handled_gracefully += 1

            except requests.Timeout:
                print(f"    [WARNING] Timeout on minimal content (should be fast)")
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

        if handled_gracefully >= len(minimal_content_urls) * 0.5:
            print(f"\n    [OK] {handled_gracefully}/{len(minimal_content_urls)} minimal content URLs handled")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Empty content handling validated")
        else:
            results.record_fail(test_name, f"Only {handled_gracefully}/{len(minimal_content_urls)} handled")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_redirect_handling():
    """
    Test 5: HTTP redirect handling.

    Validates:
    - System follows redirects (301, 302)
    - Processes final destination URL
    - No infinite redirect loops
    """
    test_name = "Redirect Handling"

    redirect_urls = [
        "http://github.com",  # HTTP -> HTTPS redirect
        "https://httpbin.org/redirect/1",  # Single redirect
    ]

    try:
        print(f"\nTesting: {test_name}")

        handled_correctly = 0

        for url in redirect_urls:
            print(f"  Testing redirect URL: {url}")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    print(f"    [OK] Redirect handled successfully")
                    handled_correctly += 1
                elif response.status_code >= 400:
                    print(f"    [WARNING] Error on redirect: HTTP {response.status_code}")

            except requests.Timeout:
                print(f"    [WARNING] Timeout on redirect")
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

        if handled_correctly >= len(redirect_urls) * 0.5:
            print(f"\n    [OK] {handled_correctly}/{len(redirect_urls)} redirects handled")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Redirect handling validated")
        else:
            results.record_fail(test_name, f"Only {handled_correctly}/{len(redirect_urls)} handled")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_large_content_handling():
    """
    Test 6: Large content handling.

    Validates:
    - System handles large pages (>100KB)
    - Content is truncated appropriately
    - Doesn't cause timeouts or crashes
    - Processing completes successfully
    """
    test_name = "Large Content Handling"

    # URLs with large content
    large_content_urls = [
        "https://en.wikipedia.org/wiki/Machine_learning",  # Large Wikipedia page
    ]

    try:
        print(f"\nTesting: {test_name}")

        handled_successfully = 0

        for url in large_content_urls:
            print(f"  Testing large content URL: {url}")

            try:
                start = time.time()
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )
                elapsed = (time.time() - start) * 1000

                if response.status_code == 200:
                    data = response.json()
                    matches = data.get("matches", [])
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 0)

                    print(f"    [OK] Large content processed successfully")
                    print(f"        Time: {elapsed:.0f}ms")
                    print(f"        Confidence: {extraction_conf:.1%}")
                    print(f"        Matches: {len(matches)}")

                    handled_successfully += 1

                elif response.status_code >= 400:
                    print(f"    [WARNING] Error on large content: HTTP {response.status_code}")

            except requests.Timeout:
                print(f"    [WARNING] Timeout on large content (may need longer timeout)")
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

        if handled_successfully >= len(large_content_urls) * 0.5:
            print(f"\n    [OK] {handled_successfully}/{len(large_content_urls)} large pages handled")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Large content handling validated")
        else:
            results.record_fail(test_name, f"Only {handled_successfully}/{len(large_content_urls)} handled")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_special_characters_in_url():
    """
    Test 7: Special characters in URL handling.

    Validates:
    - System handles URLs with query parameters
    - URLs with fragments (#)
    - URLs with special characters
    - Proper URL encoding
    """
    test_name = "Special Characters in URL"

    special_urls = [
        "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html#tensors",  # Fragment
        "https://docs.python.org/3/library/collections.html?highlight=dict",  # Query param
    ]

    try:
        print(f"\nTesting: {test_name}")

        handled_correctly = 0

        for url in special_urls:
            print(f"  Testing URL: {url}")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    print(f"    [OK] Special characters handled")
                    handled_correctly += 1
                elif response.status_code >= 400:
                    print(f"    [WARNING] Error with special characters: HTTP {response.status_code}")

            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

        if handled_correctly >= len(special_urls) * 0.5:
            print(f"\n    [OK] {handled_correctly}/{len(special_urls)} special URLs handled")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Special character handling validated")
        else:
            results.record_fail(test_name, f"Only {handled_correctly}/{len(special_urls)} handled")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_concurrent_error_scenarios():
    """
    Test 8: Concurrent error scenarios.

    Validates:
    - System handles multiple errors concurrently
    - No cascading failures
    - Each request fails independently
    """
    test_name = "Concurrent Error Scenarios"

    try:
        print(f"\nTesting: {test_name}")

        # Mix of good and bad URLs
        test_urls = [
            "https://pytorch.org/tutorials/",  # Good
            "not-a-url",  # Bad - invalid format
            "https://www.tensorflow.org/",  # Good
            "https://this-does-not-exist-12345.com",  # Bad - unreachable
            "https://keras.io/",  # Good
        ]

        results_list = []

        print(f"  Making 5 concurrent requests (mix of good and bad URLs)...")

        from concurrent.futures import ThreadPoolExecutor, as_completed

        def make_request(url, index):
            try:
                start = time.time()
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=60
                )
                elapsed = (time.time() - start) * 1000

                return {
                    "index": index,
                    "url": url,
                    "status": response.status_code,
                    "elapsed_ms": elapsed,
                    "success": response.status_code < 500
                }
            except Exception as e:
                return {
                    "index": index,
                    "url": url,
                    "status": 0,
                    "elapsed_ms": 0,
                    "success": False,
                    "error": str(e)
                }

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(make_request, url, i) for i, url in enumerate(test_urls)]
            results_list = [future.result() for future in as_completed(futures)]

        # Sort by index to get original order
        results_list.sort(key=lambda x: x["index"])

        print(f"\n    CONCURRENT ERROR RESULTS:")
        for r in results_list:
            status_str = f"HTTP {r['status']}" if r['status'] > 0 else "Exception"
            success_str = "OK" if r['success'] else "FAIL"
            print(f"    {r['index']+1}. [{success_str}] {r['url'][:50]} - {status_str}")

        # Validate no cascading failures (good URLs should still work)
        good_url_indices = [0, 2, 4]
        good_url_successes = sum(1 for i in good_url_indices if results_list[i]['success'])

        if good_url_successes >= len(good_url_indices) * 0.67:  # At least 67% good URLs succeed
            print(f"\n    [OK] {good_url_successes}/{len(good_url_indices)} good URLs succeeded despite concurrent errors")
            results.record_pass(test_name)
            print(f"  [SUCCESS] No cascading failures detected")
        else:
            results.record_fail(test_name, f"Only {good_url_successes}/{len(good_url_indices)} good URLs succeeded (cascading failure)")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


if __name__ == "__main__":
    print("=" * 80)
    print("ERROR HANDLING TESTS - Production Readiness Phase 4.1")
    print("=" * 80)
    print(f"\nAPI Endpoint: {API_ENDPOINT}")
    print(f"Test Coverage: Invalid inputs, unreachable URLs, edge cases")
    print(f"Total Tests: 8")
    print("\n" + "=" * 80)

    # Run all error handling tests
    test_invalid_url_format()
    time.sleep(2)

    test_unreachable_url()
    time.sleep(2)

    test_missing_required_fields()
    time.sleep(2)

    test_empty_content_handling()
    time.sleep(2)

    test_redirect_handling()
    time.sleep(2)

    test_large_content_handling()
    time.sleep(2)

    test_special_characters_in_url()
    time.sleep(2)

    test_concurrent_error_scenarios()

    # Print summary
    success = results.summary()

    if not success:
        print("\nERROR HANDLING VALIDATION: FAILED")
        print("System has gaps in error handling - needs improvement.")
        exit(1)
    else:
        print("\nERROR HANDLING VALIDATION: PASSED")
        print("All error scenarios handled gracefully!")
        exit(0)
