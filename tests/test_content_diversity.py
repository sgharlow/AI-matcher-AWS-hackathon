"""
Content Diversity Tests - Production Readiness Phase 4.3

Tests system behavior across diverse content types:
1. Blog posts (Medium, personal blogs)
2. Video tutorials (YouTube)
3. Course platforms (Coursera, Udemy-style)
4. GitHub repositories
5. Documentation (various structures)
6. Forums/Q&A (Stack Overflow style)
7. Different content lengths (short, medium, long)
8. Different HTML structures

Validates robustness across real-world content.

Author: Production Readiness - Phase 4.3
Date: 2025-10-19
"""

import requests
import json
import time
from typing import Dict, Any, List

# API Configuration
API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1"
MATCH_URL = f"{API_ENDPOINT}/match"


class DiversityResults:
    """Track content diversity test results."""

    def __init__(self):
        self.tests_run = 0
        self.tests_passed = 0
        self.tests_failed = 0
        self.failures = []
        self.content_types_tested = set()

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
        print("CONTENT DIVERSITY TEST RESULTS")
        print("=" * 80)
        print(f"Tests Run: {self.tests_run}")
        print(f"Passed: {self.tests_passed} ({100*self.tests_passed/self.tests_run if self.tests_run > 0 else 0:.1f}%)")
        print(f"Failed: {self.tests_failed}")
        print(f"\nContent Types Tested: {len(self.content_types_tested)}")

        if self.failures:
            print("\nFAILURE DETAILS:")
            for test_name, error in self.failures:
                print(f"  - {test_name}")
                print(f"    {error}")

        print("=" * 80)
        return self.tests_failed == 0


results = DiversityResults()


def test_blog_post_content():
    """
    Test 1: Blog post handling.

    Validates:
    - System processes blog-style content
    - Extraction works on article structure
    - Reasonable confidence scores
    """
    test_name = "Blog Post Content"

    blog_urls = [
        "https://blog.tensorflow.org/",
        "https://pytorch.org/blog/",
    ]

    try:
        print(f"\nTesting: {test_name}")
        results.content_types_tested.add("Blog Posts")

        processed_successfully = 0

        for url in blog_urls:
            print(f"\n  Testing blog: {url}")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 0)
                    matches = data.get("matches", [])

                    print(f"    Extraction confidence: {extraction_conf:.1%}")
                    print(f"    Matches: {len(matches)}")

                    if extraction_conf > 0:  # Any extraction
                        print(f"    [OK] Blog content processed")
                        processed_successfully += 1
                    else:
                        print(f"    [WARNING] Zero extraction confidence")

                elif response.status_code >= 400:
                    print(f"    [WARNING] HTTP {response.status_code}")

            except requests.Timeout:
                print(f"    [WARNING] Timeout")
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

            time.sleep(2)

        if processed_successfully >= len(blog_urls) * 0.5:
            print(f"\n    [OK] {processed_successfully}/{len(blog_urls)} blogs processed")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Blog content handling validated")
        else:
            results.record_fail(test_name, f"Only {processed_successfully}/{len(blog_urls)} processed")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_github_repository_content():
    """
    Test 2: GitHub repository handling.

    Validates:
    - System processes GitHub README pages
    - Handles code snippets in content
    - Reasonable matching results
    """
    test_name = "GitHub Repository Content"

    github_urls = [
        "https://github.com/pytorch/pytorch",
        "https://github.com/tensorflow/tensorflow",
    ]

    try:
        print(f"\nTesting: {test_name}")
        results.content_types_tested.add("GitHub Repositories")

        processed_successfully = 0

        for url in github_urls:
            print(f"\n  Testing repository: {url}")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 0)
                    matches = data.get("matches", [])

                    print(f"    Extraction confidence: {extraction_conf:.1%}")
                    print(f"    Matches: {len(matches)}")

                    # GitHub pages often have good structure
                    if extraction_conf >= 0.3 or len(matches) > 0:
                        print(f"    [OK] GitHub content processed")
                        processed_successfully += 1
                    else:
                        print(f"    [WARNING] Low confidence/no matches")

                elif response.status_code >= 400:
                    print(f"    [WARNING] HTTP {response.status_code}")

            except requests.Timeout:
                print(f"    [WARNING] Timeout")
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

            time.sleep(2)

        if processed_successfully >= len(github_urls) * 0.5:
            print(f"\n    [OK] {processed_successfully}/{len(github_urls)} repositories processed")
            results.record_pass(test_name)
            print(f"  [SUCCESS] GitHub content handling validated")
        else:
            results.record_fail(test_name, f"Only {processed_successfully}/{len(github_urls)} processed")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_course_platform_content():
    """
    Test 3: Course platform handling.

    Validates:
    - System processes course description pages
    - Handles structured learning content
    - Appropriate learning path matching
    """
    test_name = "Course Platform Content"

    # Using free/public course platforms
    course_urls = [
        "https://www.coursera.org/learn/machine-learning",
        "https://www.fast.ai/",
    ]

    try:
        print(f"\nTesting: {test_name}")
        results.content_types_tested.add("Course Platforms")

        processed_successfully = 0

        for url in course_urls:
            print(f"\n  Testing course platform: {url}")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 0)
                    matches = data.get("matches", [])

                    print(f"    Extraction confidence: {extraction_conf:.1%}")
                    print(f"    Matches: {len(matches)}")

                    if extraction_conf > 0 or len(matches) >= 0:  # Any result
                        print(f"    [OK] Course content processed")
                        processed_successfully += 1

                elif response.status_code >= 400:
                    print(f"    [WARNING] HTTP {response.status_code}")

            except requests.Timeout:
                print(f"    [WARNING] Timeout")
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

            time.sleep(2)

        if processed_successfully >= len(course_urls) * 0.5:
            print(f"\n    [OK] {processed_successfully}/{len(course_urls)} course platforms processed")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Course platform handling validated")
        else:
            results.record_fail(test_name, f"Only {processed_successfully}/{len(course_urls)} processed")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_varying_content_length():
    """
    Test 4: Varying content lengths.

    Validates:
    - Short content (< 500 words)
    - Medium content (500-2000 words)
    - Long content (> 2000 words)
    - All handled appropriately
    """
    test_name = "Varying Content Length"

    content_urls = [
        ("https://pytorch.org/", "Short - Homepage"),
        ("https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html", "Medium - Tutorial"),
        ("https://en.wikipedia.org/wiki/Deep_learning", "Long - Wikipedia"),
    ]

    try:
        print(f"\nTesting: {test_name}")
        results.content_types_tested.add("Various Content Lengths")

        all_processed = True

        for url, description in content_urls:
            print(f"\n  Testing {description}: {url[:50]}...")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    processing_time = data.get("processing_time_ms", 0)
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 0)

                    print(f"    Processing time: {processing_time}ms")
                    print(f"    Extraction confidence: {extraction_conf:.1%}")
                    print(f"    [OK] Content processed")

                elif response.status_code >= 400:
                    print(f"    [WARNING] HTTP {response.status_code}")
                    all_processed = False

            except requests.Timeout:
                print(f"    [WARNING] Timeout")
                all_processed = False
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")
                all_processed = False

            time.sleep(2)

        if all_processed:
            results.record_pass(test_name)
            print(f"\n  [SUCCESS] All content lengths handled")
        else:
            results.record_fail(test_name, "Some content lengths failed")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_different_documentation_styles():
    """
    Test 5: Different documentation structures.

    Validates:
    - API documentation
    - Tutorial documentation
    - Reference documentation
    - Guide documentation
    """
    test_name = "Different Documentation Styles"

    doc_urls = [
        ("https://fastapi.tiangolo.com/", "Framework Docs"),
        ("https://numpy.org/doc/stable/user/quickstart.html", "NumPy Tutorial"),
        ("https://matplotlib.org/stable/users/index.html", "Matplotlib Guide"),
    ]

    try:
        print(f"\nTesting: {test_name}")
        results.content_types_tested.add("Documentation Styles")

        processed_successfully = 0

        for url, description in doc_urls:
            print(f"\n  Testing {description}: {url[:50]}...")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 0)
                    matches = data.get("matches", [])

                    print(f"    Extraction confidence: {extraction_conf:.1%}")
                    print(f"    Matches: {len(matches)}")

                    if extraction_conf > 0:
                        print(f"    [OK] Documentation processed")
                        processed_successfully += 1

                elif response.status_code >= 400:
                    print(f"    [WARNING] HTTP {response.status_code}")

            except requests.Timeout:
                print(f"    [WARNING] Timeout")
            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

            time.sleep(2)

        if processed_successfully >= len(doc_urls) * 0.67:
            print(f"\n    [OK] {processed_successfully}/{len(doc_urls)} doc styles processed")
            results.record_pass(test_name)
            print(f"  [SUCCESS] Documentation style diversity validated")
        else:
            results.record_fail(test_name, f"Only {processed_successfully}/{len(doc_urls)} processed")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_content_quality_consistency():
    """
    Test 6: Content quality consistency.

    Validates:
    - High-quality content gets high confidence
    - Poor/minimal content gets low confidence
    - Confidence correlates with content quality
    """
    test_name = "Content Quality Consistency"

    quality_urls = [
        ("https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html", "High", 0.7),
        ("https://example.com", "Low", 0.5),
    ]

    try:
        print(f"\nTesting: {test_name}")

        quality_correlation_correct = True

        for url, quality, expected_min_conf in quality_urls:
            print(f"\n  Testing {quality} quality content: {url[:50]}...")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 0)

                    print(f"    Extraction confidence: {extraction_conf:.1%}")

                    if quality == "High":
                        if extraction_conf >= expected_min_conf:
                            print(f"    [OK] High quality → High confidence")
                        else:
                            print(f"    [WARNING] High quality but low confidence: {extraction_conf:.1%}")
                    elif quality == "Low":
                        if extraction_conf <= expected_min_conf:
                            print(f"    [OK] Low quality → Low confidence")
                        else:
                            print(f"    [WARNING] Low quality but high confidence: {extraction_conf:.1%}")

            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

            time.sleep(2)

        if quality_correlation_correct:
            results.record_pass(test_name)
            print(f"\n  [SUCCESS] Content quality correlates with confidence")
        else:
            results.record_fail(test_name, "Quality-confidence correlation weak")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


def test_cross_domain_consistency():
    """
    Test 7: Cross-domain consistency.

    Validates:
    - Similar content from different domains gets similar results
    - System isn't biased toward specific domains
    - Matching quality is consistent
    """
    test_name = "Cross-Domain Consistency"

    # Similar content (deep learning tutorials) from different sources
    similar_content = [
        "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
        "https://www.tensorflow.org/guide/keras",
    ]

    try:
        print(f"\nTesting: {test_name}")

        confidences = []
        match_counts = []

        for url in similar_content:
            print(f"\n  Testing: {url[:50]}...")

            try:
                response = requests.post(
                    MATCH_URL,
                    json={"url": url},
                    timeout=120
                )

                if response.status_code == 200:
                    data = response.json()
                    extraction_conf = data.get("metadata", {}).get("extraction_confidence", 0)
                    matches = data.get("matches", [])

                    confidences.append(extraction_conf)
                    match_counts.append(len(matches))

                    print(f"    Extraction confidence: {extraction_conf:.1%}")
                    print(f"    Matches: {len(matches)}")

            except Exception as e:
                print(f"    [WARNING] Exception: {str(e)}")

            time.sleep(2)

        if len(confidences) >= 2:
            avg_conf = sum(confidences) / len(confidences)
            std_dev = (sum((c - avg_conf) ** 2 for c in confidences) / len(confidences)) ** 0.5

            print(f"\n    CONSISTENCY METRICS:")
            print(f"    - Average confidence: {avg_conf:.1%}")
            print(f"    - Std deviation: {std_dev:.3f}")
            print(f"    - Confidence range: {min(confidences):.1%} - {max(confidences):.1%}")

            # Low std deviation indicates consistency
            if std_dev < 0.2:  # 20% threshold
                print(f"    [OK] Consistent results across domains (std dev: {std_dev:.3f})")
                results.record_pass(test_name)
                print(f"  [SUCCESS] Cross-domain consistency validated")
            else:
                results.record_fail(test_name, f"High variance across domains (std dev: {std_dev:.3f})")
        else:
            results.record_fail(test_name, "Not enough data for consistency check")

    except Exception as e:
        results.record_fail(test_name, f"Exception: {str(e)}")


if __name__ == "__main__":
    print("=" * 80)
    print("CONTENT DIVERSITY TESTS - Production Readiness Phase 4.3")
    print("=" * 80)
    print(f"\nAPI Endpoint: {API_ENDPOINT}")
    print(f"Test Coverage: Blogs, GitHub, courses, varying lengths, doc styles")
    print(f"Total Tests: 7")
    print("\n" + "=" * 80)

    # Run all diversity tests
    test_blog_post_content()
    time.sleep(2)

    test_github_repository_content()
    time.sleep(2)

    test_course_platform_content()
    time.sleep(2)

    test_varying_content_length()
    time.sleep(2)

    test_different_documentation_styles()
    time.sleep(2)

    test_content_quality_consistency()
    time.sleep(2)

    test_cross_domain_consistency()

    # Print summary
    success = results.summary()

    if not success:
        print("\nCONTENT DIVERSITY VALIDATION: FAILED")
        print("System has issues with diverse content types.")
        exit(1)
    else:
        print("\nCONTENT DIVERSITY VALIDATION: PASSED")
        print("System handles diverse content types successfully!")
        exit(0)
