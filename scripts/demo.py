#!/usr/bin/env python3
"""
Demo script for AI-Powered Learning Path Matcher.

Demonstrates 5 key scenarios:
1. Cache miss with high confidence matches
2. Cache hit (fast response)
3. Force refresh
4. Low confidence with new path suggestion
5. Error handling (invalid URL)
"""

import requests
import json
import time
import sys
import argparse
from typing import Dict, Any


class Colors:
    """Terminal colors for output."""
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    RED = '\033[0;31m'
    BLUE = '\033[0;34m'
    NC = '\033[0m'  # No Color


def print_header(text: str):
    """Print colored header."""
    print(f"\n{Colors.BLUE}{'='*60}{Colors.NC}")
    print(f"{Colors.BLUE}{text}{Colors.NC}")
    print(f"{Colors.BLUE}{'='*60}{Colors.NC}\n")


def print_success(text: str):
    """Print success message."""
    print(f"{Colors.GREEN}✓ {text}{Colors.NC}")


def print_error(text: str):
    """Print error message."""
    print(f"{Colors.RED}✗ {text}{Colors.NC}")


def print_info(text: str):
    """Print info message."""
    print(f"{Colors.YELLOW}→ {text}{Colors.NC}")


def make_request(
    api_endpoint: str,
    api_key: str,
    url: str,
    force_refresh: bool = False,
    include_reasoning: bool = True
) -> tuple[Dict[Any, Any], int]:
    """
    Make API request and return response + time.

    Args:
        api_endpoint: API Gateway endpoint
        api_key: API key for authentication
        url: URL to analyze
        force_refresh: Bypass cache
        include_reasoning: Include detailed reasoning

    Returns:
        Tuple of (response dict, time in ms)
    """
    headers = {
        'X-API-Key': api_key,
        'Content-Type': 'application/json'
    }

    payload = {
        'url': url,
        'force_refresh': force_refresh,
        'include_reasoning': include_reasoning
    }

    start_time = time.time()
    response = requests.post(
        f"{api_endpoint}/match",
        headers=headers,
        json=payload
    )
    elapsed_ms = int((time.time() - start_time) * 1000)

    return response.json(), elapsed_ms


def scenario_1_cache_miss(api_endpoint: str, api_key: str):
    """Scenario 1: Cache miss with high confidence matches."""
    print_header("Scenario 1: Cache Miss (First Request)")

    url = "https://www.coursera.org/learn/machine-learning"
    print_info(f"Analyzing: {url}")

    try:
        result, elapsed = make_request(api_endpoint, api_key, url)

        print_success(f"Response received in {elapsed}ms")
        print(f"\nCached: {result.get('cached', False)}")
        print(f"Processing Time: {result.get('processing_time_ms', 0)}ms")

        matches = result.get('matches', [])
        print(f"\nTop {len(matches)} Matches:")
        for i, match in enumerate(matches, 1):
            print(f"\n  {i}. {match['learning_path']}")
            print(f"     Confidence: {match['confidence']:.2f}")
            print(f"     Reasoning: {match['reasoning']}")
            print(f"     Factors:")
            print(f"       - Semantic Similarity: {match['match_factors']['semantic_similarity']:.2f}")
            print(f"       - Keyword Overlap: {match['match_factors']['keyword_overlap']:.2f}")
            print(f"       - Topic Coverage: {match['match_factors']['topic_coverage']:.2f}")

    except Exception as e:
        print_error(f"Request failed: {str(e)}")


def scenario_2_cache_hit(api_endpoint: str, api_key: str):
    """Scenario 2: Cache hit (fast response)."""
    print_header("Scenario 2: Cache Hit (Repeat Request)")

    url = "https://www.coursera.org/learn/machine-learning"
    print_info(f"Re-analyzing same URL: {url}")

    try:
        result, elapsed = make_request(api_endpoint, api_key, url)

        print_success(f"Response received in {elapsed}ms (should be <500ms)")
        print(f"\nCached: {result.get('cached', False)}")
        print(f"Cache Expires: {result.get('cache_expires_at', 'N/A')}")
        print(f"Original Processing Time: {result.get('original_processing_time_ms', 0)}ms")

        if result.get('cached'):
            print_success("Cache hit! Response was served from cache.")
        else:
            print_error("Expected cache hit but got cache miss")

    except Exception as e:
        print_error(f"Request failed: {str(e)}")


def scenario_3_force_refresh(api_endpoint: str, api_key: str):
    """Scenario 3: Force refresh (bypass cache)."""
    print_header("Scenario 3: Force Refresh")

    url = "https://www.coursera.org/learn/machine-learning"
    print_info(f"Force refreshing: {url}")

    try:
        result, elapsed = make_request(api_endpoint, api_key, url, force_refresh=True)

        print_success(f"Response received in {elapsed}ms")
        print(f"\nCached: {result.get('cached', False)}")
        print(f"Processing Time: {result.get('processing_time_ms', 0)}ms")

        if not result.get('cached'):
            print_success("Cache bypassed successfully - fresh analysis performed")
        else:
            print_error("Expected cache bypass but got cached result")

    except Exception as e:
        print_error(f"Request failed: {str(e)}")


def scenario_4_low_confidence(api_endpoint: str, api_key: str):
    """Scenario 4: Low confidence with new path suggestion."""
    print_header("Scenario 4: Low Confidence (New Path Suggestion)")

    # Use a URL about a niche topic not well covered
    url = "https://example.com/quantum-computing-blockchain-integration"
    print_info(f"Analyzing niche topic: {url}")
    print_info("(Note: This may fail if URL is unreachable)")

    try:
        result, elapsed = make_request(api_endpoint, api_key, url)

        print_success(f"Response received in {elapsed}ms")

        matches = result.get('matches', [])
        if matches:
            print(f"\nTop match confidence: {matches[0]['confidence']:.2f}")

        suggested = result.get('suggested_new_path')
        if suggested:
            print_success("System suggested a new learning path!")
            print(f"\nSuggested Path: {suggested['name']}")
            print(f"Reasoning: {suggested['reasoning']}")
            print(f"Topics: {', '.join(suggested['extracted_topics'])}")
            print(f"Confidence: {suggested['confidence']:.2f}")
        else:
            print_info("No new path suggestion (existing paths were sufficient)")

    except Exception as e:
        print_error(f"Request failed: {str(e)}")


def scenario_5_error_handling(api_endpoint: str, api_key: str):
    """Scenario 5: Error handling (invalid URL)."""
    print_header("Scenario 5: Error Handling")

    invalid_url = "not-a-valid-url"
    print_info(f"Testing with invalid URL: {invalid_url}")

    try:
        headers = {
            'X-API-Key': api_key,
            'Content-Type': 'application/json'
        }

        payload = {'url': invalid_url}

        response = requests.post(
            f"{api_endpoint}/match",
            headers=headers,
            json=payload
        )

        if response.status_code == 400:
            result = response.json()
            print_success("API correctly rejected invalid URL")
            print(f"\nError Type: {result.get('error')}")
            print(f"Message: {result.get('message')}")
        else:
            print_error(f"Unexpected status code: {response.status_code}")

    except Exception as e:
        print_error(f"Request failed: {str(e)}")


def main():
    """Main demo execution."""
    parser = argparse.ArgumentParser(
        description="Demo script for Learning Path Matcher API"
    )
    parser.add_argument(
        '--api-endpoint',
        required=True,
        help='API Gateway endpoint URL'
    )
    parser.add_argument(
        '--api-key',
        required=True,
        help='API key for authentication'
    )
    parser.add_argument(
        '--scenario',
        type=int,
        choices=[1, 2, 3, 4, 5],
        help='Run specific scenario only (1-5)'
    )

    args = parser.parse_args()

    # Ensure endpoint doesn't have trailing slash
    api_endpoint = args.api_endpoint.rstrip('/')

    print(f"\n{Colors.GREEN}AI-Powered Learning Path Matcher - Demo{Colors.NC}")
    print(f"{Colors.GREEN}AWS AI Agent Global Hackathon 2025{Colors.NC}\n")
    print(f"API Endpoint: {api_endpoint}")
    print(f"API Key: {args.api_key[:8]}...")

    # Run scenarios
    if args.scenario:
        scenarios = {
            1: scenario_1_cache_miss,
            2: scenario_2_cache_hit,
            3: scenario_3_force_refresh,
            4: scenario_4_low_confidence,
            5: scenario_5_error_handling
        }
        scenarios[args.scenario](api_endpoint, args.api_key)
    else:
        # Run all scenarios
        scenario_1_cache_miss(api_endpoint, args.api_key)
        time.sleep(2)  # Brief pause between scenarios

        scenario_2_cache_hit(api_endpoint, args.api_key)
        time.sleep(2)

        scenario_3_force_refresh(api_endpoint, args.api_key)
        time.sleep(2)

        scenario_4_low_confidence(api_endpoint, args.api_key)
        time.sleep(2)

        scenario_5_error_handling(api_endpoint, args.api_key)

    print_header("Demo Complete!")
    print("All scenarios executed successfully.\n")


if __name__ == "__main__":
    main()
