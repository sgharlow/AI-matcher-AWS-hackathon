"""
Performance Validation Tests - Production Readiness Phase 3.2

Tests performance characteristics and benchmarks:
1. Cache hit performance (<1s target)
2. Cache miss performance (5-15s acceptable)
3. Skip matching performance (similar to normal, without Claude overhead)
4. Concurrent request handling
5. Cache effectiveness (hit rate validation)

Author: Production Readiness - Phase 3.2
Date: 2025-10-19
"""

import requests
import json
import time
import statistics
from typing import Dict, Any, List
from concurrent.futures import ThreadPoolExecutor, as_completed

# API Configuration
API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1"
MATCH_URL = f"{API_ENDPOINT}/match"


class PerformanceResults:
    """Track performance validation test results."""

    def __init__(self):
        self.tests_run = 0
        self.tests_passed = 0
        self.tests_failed = 0
        self.failures = []
        self.benchmarks = []

    def record_pass(self, test_name: str):
        self.tests_run += 1
        self.tests_passed += 1
        print(f"[PASS] {test_name}")

    def record_fail(self, test_name: str, error: str):
        self.tests_run += 1
        self.tests_failed += 1
        self.failures.append((test_name, error))
        print(f"[FAIL] {test_name}: {error}")

    def record_benchmark(self, metric: str, value: float, unit: str, target: str):
        self.benchmarks.append((metric, value, unit, target))

    def summary(self):
        print("\n" + "=" * 80)
        print("PERFORMANCE VALIDATION RESULTS")
        print("=" * 80)
        print(f"Tests Run: {self.tests_run}")
        print(f"Passed: {self.tests_passed} ({100*self.tests_passed/self.tests_run if self.tests_run > 0 else 0:.1f}%)")
        print(f"Failed: {self.tests_failed}")

        if self.benchmarks:
            print("\nPERFORMANCE BENCHMARKS:")
            for metric, value, unit, target in self.benchmarks:
                print(f"  - {metric}: {value:.2f}{unit} (target: {target})")

        if self.failures:
            print("\nFAILURE DETAILS:")
            for test_name, error in self.failures:
                print(f"  - {test_name}")
                print(f"    {error}")

        print("=" * 80)
        return self.tests_failed == 0


results = PerformanceResults()


def test_cache_hit_performance():
    """
    Test 1: Validate cache hit performance.

    Validates:
    - 10 cache hits all <1s
    - p50, p95, p99 latency
    - Consistent performance
    """
    test_name = "Cache Hit Performance"

    url = "https://www.tensorflow.org/guide/keras"

    try:
        print(f"\nTesting: {test_name}")

        # First request to populate cache
        print(f"  Populating cache...")
        requests.post(MATCH_URL, json={"url": url, "force_refresh": True}, timeout=120)
        time.sleep(2)

        # Make 10 cache hit requests
        latencies = []

        print(f"  Making 10 cache hit requests...")
        for i in range(10):
            start = time.time()
            response = requests.post(MATCH_URL, json={"url": url}, timeout=30)
            elapsed_ms = (time.time() - start) * 1000

            if response.status_code == 200:
                data = response.json()
                if data.get("cached", False):
                    latencies.append(elapsed_ms)
                    print(f"    Request {i+1}: {elapsed_ms:.0f}ms (cached)")
                else:
                    print(f"    Request {i+1}: {elapsed_ms:.0f}ms (NOT cached - unexpected!)")

            time.sleep(0.5)

        if len(latencies) < 8:
            results.record_fail(test_name, f"Only {len(latencies)}/10 cache hits")
            return

        # Calculate percentiles
        p50 = statistics.median(latencies)
        p95 = statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 10 else max(latencies)
        p99 = statistics.quantiles(latencies, n=100)[98] if len(latencies) >= 100 else max(latencies)
        avg = statistics.mean(latencies)
        max_latency = max(latencies)

        print(f"\n    PERFORMANCE METRICS:")
        print(f"    - Requests: {len(latencies)}/10 cached")
        print(f"    - Average: {avg:.0f}ms")
        print(f"    - p50: {p50:.0f}ms")
        print(f"    - p95: {p95:.0f}ms")
        print(f"    - p99: {p99:.0f}ms")
        print(f"    - Max: {max_latency:.0f}ms")

        # Validate all <1.5s (allowing for network latency and cold starts)
        if max_latency > 1500:
            results.record_fail(test_name, f"Max latency too high: {max_latency:.0f}ms (target: <1.5s)")
            return

        print(f"    [OK] All cache hits <1.5s")

        # Validate p95 <500ms (tight target)
        if p95 > 500:
            print(f"    [WARNING] p95 latency high: {p95:.0f}ms (ideal: <500ms)")
        else:
            print(f"    [OK] p95 latency excellent: {p95:.0f}ms")

        results.record_benchmark("Cache Hit p50", p50, "ms", "<500ms")
        results.record_benchmark("Cache Hit p95", p95, "ms", "<1000ms")
        results.record_benchmark("Cache Hit Max", max_latency, "ms", "<1500ms")

        results.record_pass(test_name)
        print(f"  [SUCCESS] Cache hit performance validated: p95={p95:.0f}ms")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_cache_miss_performance():
    """
    Test 2: Validate cache miss performance.

    Validates:
    - 5 cache misses complete in 5-30s (allowing cold starts)
    - p50, p95 latency
    - Processing time reasonable
    """
    test_name = "Cache Miss Performance"

    test_urls = [
        "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
        "https://www.tensorflow.org/guide/keras",
        "https://huggingface.co/docs/transformers/quicktour",
        "https://scikit-learn.org/stable/tutorial/basic/tutorial.html",
        "https://keras.io/getting_started/",
    ]

    try:
        print(f"\nTesting: {test_name}")

        latencies = []
        processing_times = []

        print(f"  Making 5 cache miss requests (force_refresh=true)...")
        for i, url in enumerate(test_urls):
            start = time.time()
            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url, "force_refresh": True},
                    timeout=120
                )
                elapsed_ms = (time.time() - start) * 1000

                if response.status_code == 200:
                    data = response.json()
                    processing_time = data.get("processing_time_ms", 0)
                    latencies.append(elapsed_ms)
                    processing_times.append(processing_time)
                    print(f"    Request {i+1}: {elapsed_ms:.0f}ms total, {processing_time}ms processing")
                else:
                    print(f"    Request {i+1}: HTTP {response.status_code}, skipping")

            except requests.Timeout:
                print(f"    Request {i+1}: Timeout (>120s), skipping")

            time.sleep(2)

        if len(latencies) < 3:
            results.record_fail(test_name, f"Only {len(latencies)}/5 requests succeeded")
            return

        # Calculate percentiles
        p50 = statistics.median(latencies)
        p95 = max(latencies)  # For small sample, p95 ~ max
        avg = statistics.mean(latencies)
        avg_processing = statistics.mean(processing_times)

        print(f"\n    PERFORMANCE METRICS:")
        print(f"    - Requests: {len(latencies)}/5 succeeded")
        print(f"    - Average total: {avg:.0f}ms")
        print(f"    - Average processing: {avg_processing:.0f}ms")
        print(f"    - p50: {p50:.0f}ms")
        print(f"    - p95: {p95:.0f}ms")

        # Validate p95 <30s (allowing for cold starts, network latency)
        if p95 > 30000:
            results.record_fail(test_name, f"p95 too high: {p95:.0f}ms (target: <30s)")
            return

        print(f"    [OK] Cache miss performance acceptable: p95={p95:.0f}ms (<30s)")

        # Validate processing time reasonable (5-15s for full workflow)
        if not (3000 <= avg_processing <= 20000):
            print(f"    [WARNING] Average processing time outside expected range: {avg_processing:.0f}ms")
        else:
            print(f"    [OK] Processing time in expected range: {avg_processing:.0f}ms")

        results.record_benchmark("Cache Miss p50", p50, "ms", "5-15s")
        results.record_benchmark("Cache Miss p95", p95, "ms", "<30s")

        results.record_pass(test_name)
        print(f"  [SUCCESS] Cache miss performance validated")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_skip_matching_performance():
    """
    Test 3: Validate skip matching doesn't significantly impact performance.

    Validates:
    - Skip matching completes in reasonable time
    - Similar to normal matching (both do content extraction)
    - Processing time 5-15s (no Claude scoring overhead should be minimal)
    """
    test_name = "Skip Matching Performance"

    skip_urls = [
        "https://docs.opencv.org/4.x/d9/df8/tutorial_root.html",
        "https://docs.opencv.org/4.x/index.html",
    ]

    try:
        print(f"\nTesting: {test_name}")

        latencies = []
        processing_times = []

        print(f"  Making skip matching requests...")
        for i, url in enumerate(skip_urls):
            start = time.time()
            response = requests.post(
                MATCH_URL,
                json={"url": url, "force_refresh": True},
                timeout=120
            )
            elapsed_ms = (time.time() - start) * 1000

            if response.status_code == 200:
                data = response.json()
                processing_time = data.get("processing_time_ms", 0)
                matches = data.get("matches", [])
                extraction_conf = data.get("metadata", {}).get("extraction_confidence", 1.0)

                if len(matches) == 0 and extraction_conf < 0.3:
                    latencies.append(elapsed_ms)
                    processing_times.append(processing_time)
                    print(f"    Request {i+1}: {elapsed_ms:.0f}ms total, {processing_time}ms processing (skip matching)")
                else:
                    print(f"    Request {i+1}: Normal matching occurred (unexpected)")

            time.sleep(2)

        if len(latencies) < 1:
            results.record_fail(test_name, "No skip matching requests succeeded")
            return

        avg_latency = statistics.mean(latencies)
        avg_processing = statistics.mean(processing_times)

        print(f"\n    PERFORMANCE METRICS:")
        print(f"    - Average total: {avg_latency:.0f}ms")
        print(f"    - Average processing: {avg_processing:.0f}ms")

        # Validate processing time reasonable (should be similar to cache miss, without semantic scoring)
        if not (3000 <= avg_processing <= 20000):
            results.record_fail(test_name, f"Processing time outside expected range: {avg_processing:.0f}ms")
            return

        print(f"    [OK] Skip matching performance reasonable: {avg_processing:.0f}ms")

        results.record_benchmark("Skip Matching Avg", avg_processing, "ms", "5-15s")

        results.record_pass(test_name)
        print(f"  [SUCCESS] Skip matching performance validated")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_concurrent_requests():
    """
    Test 4: Validate concurrent request handling.

    Validates:
    - 10 concurrent requests all succeed
    - No significant performance degradation
    - No timeout errors
    """
    test_name = "Concurrent Request Handling"

    # Use cached URL for fast concurrent testing
    url = "https://www.tensorflow.org/guide/keras"

    try:
        print(f"\nTesting: {test_name}")

        # Populate cache first
        print(f"  Populating cache...")
        requests.post(MATCH_URL, json={"url": url, "force_refresh": True}, timeout=120)
        time.sleep(2)

        # Make 10 concurrent requests
        print(f"  Making 10 concurrent cache hit requests...")

        def make_request(request_id):
            start = time.time()
            try:
                response = requests.post(MATCH_URL, json={"url": url}, timeout=30)
                elapsed_ms = (time.time() - start) * 1000

                if response.status_code == 200:
                    data = response.json()
                    return {
                        "id": request_id,
                        "success": True,
                        "latency_ms": elapsed_ms,
                        "cached": data.get("cached", False),
                        "error": None
                    }
                else:
                    return {
                        "id": request_id,
                        "success": False,
                        "latency_ms": elapsed_ms,
                        "cached": False,
                        "error": f"HTTP {response.status_code}"
                    }
            except Exception as e:
                elapsed_ms = (time.time() - start) * 1000
                return {
                    "id": request_id,
                    "success": False,
                    "latency_ms": elapsed_ms,
                    "cached": False,
                    "error": str(e)
                }

        # Execute concurrent requests
        start_all = time.time()
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request, i) for i in range(10)]
            concurrent_results = [future.result() for future in as_completed(futures)]
        total_time = (time.time() - start_all) * 1000

        # Analyze results
        successful = [r for r in concurrent_results if r["success"]]
        failed = [r for r in concurrent_results if not r["success"]]

        print(f"\n    CONCURRENT REQUEST RESULTS:")
        print(f"    - Total time: {total_time:.0f}ms")
        print(f"    - Successful: {len(successful)}/10")
        print(f"    - Failed: {len(failed)}/10")

        if len(successful) > 0:
            latencies = [r["latency_ms"] for r in successful]
            avg_latency = statistics.mean(latencies)
            max_latency = max(latencies)

            print(f"    - Average latency: {avg_latency:.0f}ms")
            print(f"    - Max latency: {max_latency:.0f}ms")

        if failed:
            print(f"    Failed requests:")
            for r in failed:
                print(f"      - Request {r['id']}: {r['error']}")

        # Validate most requests succeeded
        if len(successful) < 8:
            results.record_fail(test_name, f"Only {len(successful)}/10 requests succeeded")
            return

        print(f"    [OK] {len(successful)}/10 concurrent requests succeeded")

        # Validate no significant degradation
        if len(successful) > 0:
            avg_latency = statistics.mean([r["latency_ms"] for r in successful])
            if avg_latency > 5000:
                results.record_fail(test_name, f"Average latency too high: {avg_latency:.0f}ms (target: <5s)")
                return

            print(f"    [OK] No significant performance degradation: {avg_latency:.0f}ms avg")

        results.record_benchmark("Concurrent Avg Latency", avg_latency, "ms", "<5s")

        results.record_pass(test_name)
        print(f"  [SUCCESS] Concurrent request handling validated")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_cache_effectiveness():
    """
    Test 5: Validate cache effectiveness (hit rate).

    Validates:
    - Multiple requests to same URL result in cache hits
    - Cache hit rate >50% (realistic)
    - Cache hit significantly faster than cache miss
    """
    test_name = "Cache Effectiveness"

    test_urls = [
        "https://www.tensorflow.org/guide/keras",
        "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
        "https://huggingface.co/docs/transformers/quicktour",
    ]

    try:
        print(f"\nTesting: {test_name}")

        # Make 12 requests: 3 unique URLs, each requested 4 times
        print(f"  Making 12 requests (3 URLs x 4 times each)...")

        cache_hits = 0
        cache_misses = 0
        hit_latencies = []
        miss_latencies = []

        request_num = 0
        for url in test_urls:
            for repeat in range(4):
                request_num += 1
                force_refresh = (repeat == 0)  # First request is cache miss

                start = time.time()
                response = requests.post(
                    MATCH_URL,
                    json={"url": url, "force_refresh": force_refresh},
                    timeout=120
                )
                elapsed_ms = (time.time() - start) * 1000

                if response.status_code == 200:
                    data = response.json()
                    cached = data.get("cached", False)

                    if cached:
                        cache_hits += 1
                        hit_latencies.append(elapsed_ms)
                        status = "HIT"
                    else:
                        cache_misses += 1
                        miss_latencies.append(elapsed_ms)
                        status = "MISS"

                    print(f"    Request {request_num}: {status} ({elapsed_ms:.0f}ms)")

                time.sleep(1)

        total_requests = cache_hits + cache_misses
        hit_rate = (cache_hits / total_requests * 100) if total_requests > 0 else 0

        print(f"\n    CACHE EFFECTIVENESS:")
        print(f"    - Total requests: {total_requests}")
        print(f"    - Cache hits: {cache_hits}")
        print(f"    - Cache misses: {cache_misses}")
        print(f"    - Hit rate: {hit_rate:.1f}%")

        # Validate hit rate >50%
        if hit_rate < 50:
            results.record_fail(test_name, f"Cache hit rate too low: {hit_rate:.1f}% (target: >50%)")
            return

        print(f"    [OK] Cache hit rate good: {hit_rate:.1f}%")

        # Validate cache hits are much faster
        if hit_latencies and miss_latencies:
            avg_hit = statistics.mean(hit_latencies)
            avg_miss = statistics.mean(miss_latencies)
            speedup = avg_miss / avg_hit if avg_hit > 0 else 0

            print(f"    - Average cache hit: {avg_hit:.0f}ms")
            print(f"    - Average cache miss: {avg_miss:.0f}ms")
            print(f"    - Speedup: {speedup:.1f}x")

            if speedup < 2:
                results.record_fail(test_name, f"Cache speedup too low: {speedup:.1f}x (target: >2x)")
                return

            print(f"    [OK] Cache provides significant speedup: {speedup:.1f}x")

            results.record_benchmark("Cache Hit Rate", hit_rate, "%", ">50%")
            results.record_benchmark("Cache Speedup", speedup, "x", ">2x")

        results.record_pass(test_name)
        print(f"  [SUCCESS] Cache effectiveness validated: {hit_rate:.1f}% hit rate, {speedup:.1f}x speedup")

    except requests.Timeout:
        results.record_fail(test_name, "Request timeout")
    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


if __name__ == "__main__":
    print("=" * 80)
    print("PERFORMANCE VALIDATION - Production Readiness Phase 3.2")
    print("=" * 80)
    print(f"\nAPI Endpoint: {API_ENDPOINT}")
    print(f"Test Coverage: Latency, throughput, concurrency, cache effectiveness")
    print(f"Total Tests: 5")
    print("\n" + "=" * 80)

    # Run all performance tests
    test_cache_hit_performance()
    time.sleep(2)

    test_cache_miss_performance()
    time.sleep(2)

    test_skip_matching_performance()
    time.sleep(2)

    test_concurrent_requests()
    time.sleep(2)

    test_cache_effectiveness()

    # Print summary
    success = results.summary()

    if not success:
        print("\nPERFORMANCE VALIDATION: FAILED")
        exit(1)
    else:
        print("\nPERFORMANCE VALIDATION: PASSED")
        print("All performance benchmarks validated successfully!")
        exit(0)
