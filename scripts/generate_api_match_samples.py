"""
Generate Sample Match Report using API

Tests a curated list of educational URLs and generates a report showing:
- URL analyzed
- Top matched learning path
- Confidence score
- Reasoning
- Match factors

This demonstrates real system performance without requiring direct database access.

Author: Reporting & Analytics
Date: 2025-10-19
"""

import requests
import json
import time
from datetime import datetime
from typing import List, Dict, Any


# API Configuration
API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1"
MATCH_URL = f"{API_ENDPOINT}/match"


# Curated list of diverse educational URLs
SAMPLE_URLS = [
    # Python & Machine Learning
    "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
    "https://www.tensorflow.org/tutorials/keras/classification",
    "https://scikit-learn.org/stable/tutorial/basic/tutorial.html",

    # NLP & Transformers
    "https://huggingface.co/docs/transformers/quicktour",
    "https://github.com/huggingface/transformers",

    # Deep Learning Courses
    "https://www.fast.ai/posts/2022-07-21-dl-coders-22.html",
    "https://www.coursera.org/learn/neural-networks-deep-learning",

    # Data Science
    "https://pandas.pydata.org/docs/getting_started/intro_tutorials/01_table_oriented.html",
    "https://numpy.org/doc/stable/user/quickstart.html",

    # Web Development
    "https://react.dev/learn",
    "https://nextjs.org/learn/basics/create-nextjs-app",

    # Computer Vision
    "https://docs.opencv.org/4.x/d9/df8/tutorial_root.html",

    # Cloud & MLOps
    "https://aws.amazon.com/getting-started/hands-on/build-train-deploy-machine-learning-model-sagemaker/",

    # Databases
    "https://www.postgresql.org/docs/current/tutorial.html",

    # Programming Fundamentals
    "https://docs.python.org/3/tutorial/",
    "https://javascript.info/",

    # System Design
    "https://github.com/donnemartin/system-design-primer",

    # Mathematics for ML
    "https://www.khanacademy.org/math/linear-algebra",

    # Statistics
    "https://seeing-theory.brown.edu/",

    # Additional URLs (up to 20)
    "https://www.kaggle.com/learn/intro-to-machine-learning",
]


def analyze_url(url: str, force_refresh: bool = False) -> Dict[str, Any]:
    """
    Analyze a URL using the API.

    Args:
        url: URL to analyze
        force_refresh: Whether to bypass cache

    Returns:
        API response or error dict
    """
    try:
        response = requests.post(
            MATCH_URL,
            json={"url": url, "force_refresh": force_refresh},
            timeout=120  # 2 minutes for cache miss
        )

        if response.status_code == 200:
            return response.json()
        else:
            return {
                "error": True,
                "status_code": response.status_code,
                "message": response.text
            }
    except requests.exceptions.Timeout:
        return {
            "error": True,
            "message": "Request timeout (>120s)"
        }
    except Exception as e:
        return {
            "error": True,
            "message": str(e)
        }


def extract_top_match(result: Dict[str, Any]) -> Dict[str, Any]:
    """Extract top match from API response."""
    if result.get('error'):
        return {
            'learning_path': 'ERROR',
            'confidence': 0.0,
            'reasoning': result.get('message', 'Unknown error'),
            'match_factors': {}
        }

    matches = result.get('matches', [])

    if not matches:
        return {
            'learning_path': 'No match found',
            'confidence': 0.0,
            'reasoning': 'Content did not meet quality threshold',
            'match_factors': {}
        }

    top_match = matches[0]
    return {
        'learning_path': top_match.get('learning_path', 'Unknown'),
        'confidence': top_match.get('confidence', 0.0),
        'reasoning': top_match.get('reasoning', 'No reasoning provided'),
        'match_factors': top_match.get('match_factors', {})
    }


def format_report_text(results: List[Dict[str, Any]]) -> str:
    """Format results as text report."""
    report = []
    report.append("=" * 100)
    report.append("LEARNING PATH MATCHER - SAMPLE MATCH REPORT")
    report.append("=" * 100)
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append(f"Total URLs: {len(results)}")
    report.append("=" * 100)
    report.append("")

    for idx, result in enumerate(results, 1):
        url = result['url']
        top_match = result['top_match']
        cached = result.get('cached', False)
        processing_time = result.get('processing_time_ms', 0)

        report.append(f"[{idx}] URL ANALYZED")
        report.append("-" * 100)
        report.append(f"URL: {url}")
        report.append(f"Cached: {'Yes' if cached else 'No'}")
        report.append(f"Processing Time: {processing_time}ms ({processing_time/1000:.1f}s)")
        report.append("")
        report.append(f"TOP MATCH: {top_match['learning_path']}")
        report.append(f"Confidence: {top_match['confidence']:.1%}")
        report.append("")
        report.append("REASONING:")
        report.append(f"  {top_match['reasoning']}")
        report.append("")

        if top_match['match_factors']:
            report.append("MATCH FACTORS:")
            factors = top_match['match_factors']
            if 'claude_semantic_score' in factors:
                report.append(f"  - Claude Semantic Score: {factors['claude_semantic_score']:.1%}")
            if 'semantic_similarity' in factors:
                report.append(f"  - Vector Similarity: {factors['semantic_similarity']:.1%}")
            if 'keyword_overlap' in factors:
                report.append(f"  - Keyword Overlap: {factors['keyword_overlap']:.1%}")
            report.append("")

        report.append("")

    report.append("=" * 100)
    report.append("END OF REPORT")
    report.append("=" * 100)

    return "\n".join(report)


def format_report_markdown(results: List[Dict[str, Any]]) -> str:
    """Format results as Markdown report."""
    report = []
    report.append("# Learning Path Matcher - Sample Match Report")
    report.append("")
    report.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append(f"**Total URLs:** {len(results)}")
    report.append("")
    report.append("---")
    report.append("")

    for idx, result in enumerate(results, 1):
        url = result['url']
        top_match = result['top_match']
        cached = result.get('cached', False)
        processing_time = result.get('processing_time_ms', 0)

        report.append(f"## {idx}. {top_match['learning_path']}")
        report.append("")
        report.append(f"**URL:** {url}")
        report.append(f"**Confidence:** {top_match['confidence']:.1%}")
        report.append(f"**Cached:** {'Yes' if cached else 'No'}")
        report.append(f"**Processing Time:** {processing_time}ms")
        report.append("")
        report.append("### Reasoning")
        report.append(f"> {top_match['reasoning']}")
        report.append("")

        if top_match['match_factors']:
            report.append("### Match Factors")
            factors = top_match['match_factors']
            report.append("| Factor | Score |")
            report.append("|--------|-------|")
            if 'claude_semantic_score' in factors:
                report.append(f"| Claude Semantic Score | {factors['claude_semantic_score']:.1%} |")
            if 'semantic_similarity' in factors:
                report.append(f"| Vector Similarity | {factors['semantic_similarity']:.1%} |")
            if 'keyword_overlap' in factors:
                report.append(f"| Keyword Overlap | {factors['keyword_overlap']:.1%} |")
            report.append("")

        report.append("---")
        report.append("")

    return "\n".join(report)


def generate_report(limit: int = 20):
    """Generate match report by testing URLs via API."""
    print("\nGenerating Sample Match Report via API...")
    print(f"API Endpoint: {API_ENDPOINT}")
    print(f"Testing up to {limit} URLs")
    print("")

    urls_to_test = SAMPLE_URLS[:limit]
    results = []

    for idx, url in enumerate(urls_to_test, 1):
        print(f"[{idx}/{len(urls_to_test)}] Analyzing: {url}")

        # Analyze URL
        response = analyze_url(url)

        # Extract top match
        top_match = extract_top_match(response)

        # Store result
        results.append({
            'url': url,
            'top_match': top_match,
            'cached': response.get('cached', False),
            'processing_time_ms': response.get('processing_time_ms', 0)
        })

        print(f"  -> {top_match['learning_path']} ({top_match['confidence']:.1%})")

        # Rate limiting
        if not response.get('cached'):
            print("  (Waiting 2s before next request...)")
            time.sleep(2)

    print("")
    print("[OK] All URLs analyzed")
    print("")

    # Generate reports
    print("Generating reports...")

    # Text report
    report_text = format_report_text(results)
    with open('MATCH_REPORT.txt', 'w', encoding='utf-8') as f:
        f.write(report_text)
    print("[OK] Text report saved to: MATCH_REPORT.txt")

    # Markdown report
    report_md = format_report_markdown(results)
    with open('MATCH_REPORT.md', 'w', encoding='utf-8') as f:
        f.write(report_md)
    print("[OK] Markdown report saved to: MATCH_REPORT.md")

    # Print text report to console
    print("")
    print(report_text)

    # Summary statistics
    confidences = [r['top_match']['confidence'] for r in results if r['top_match']['confidence'] > 0]

    if confidences:
        avg_confidence = sum(confidences) / len(confidences)

        print("")
        print("=" * 100)
        print("SUMMARY STATISTICS")
        print("=" * 100)
        print(f"Total URLs Tested: {len(results)}")
        print(f"Successful Matches: {len(confidences)}")
        print(f"Failed/No Match: {len(results) - len(confidences)}")
        print(f"Average Confidence: {avg_confidence:.1%}")
        print(f"Highest Confidence: {max(confidences):.1%}")
        print(f"Lowest Confidence: {min(confidences):.1%}")
        print(f"URLs with Confidence > 50%: {sum(1 for c in confidences if c > 0.5)}")
        print(f"URLs with Confidence > 70%: {sum(1 for c in confidences if c > 0.7)}")

        # Cache statistics
        cached_count = sum(1 for r in results if r.get('cached'))
        print(f"\nCache Hit Rate: {cached_count}/{len(results)} ({cached_count/len(results)*100:.1f}%)")

        # Top learning paths
        from collections import Counter
        learning_paths = [r['top_match']['learning_path'] for r in results if r['top_match']['confidence'] > 0]
        top_paths = Counter(learning_paths).most_common(5)

        print("\nTOP 5 MATCHED LEARNING PATHS:")
        for path, count in top_paths:
            print(f"  - {path}: {count} matches ({count/len(results)*100:.1f}%)")

        print("=" * 100)


if __name__ == "__main__":
    import sys

    limit = 20
    if len(sys.argv) > 1:
        try:
            limit = int(sys.argv[1])
        except ValueError:
            print(f"Invalid limit: {sys.argv[1]}, using default: 20")

    generate_report(limit)
