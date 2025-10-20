"""
Generate Sample Match Report from Database

Extracts the top 20 cached results showing:
- URL analyzed
- Top matched learning path
- Confidence score
- Reasoning (why it matched)
- Match factors breakdown

This demonstrates the system's actual performance on real URLs.

Author: Reporting & Analytics
Date: 2025-10-19
"""

import asyncio
import asyncpg
import json
import os
from datetime import datetime
from typing import List, Dict, Any


async def get_database_connection():
    """Connect to Aurora PostgreSQL database."""
    # Database credentials from environment or AWS Secrets Manager
    db_host = os.environ.get('DB_ENDPOINT', 'learning-matcher-db.cluster-cxasoh0arene.us-east-1.rds.amazonaws.com')
    db_name = os.environ.get('DB_NAME', 'learning_matcher')
    db_user = os.environ.get('DB_USER', 'postgres')
    db_password = os.environ.get('DB_PASSWORD')

    if not db_password:
        print("ERROR: DB_PASSWORD environment variable not set")
        print("Set it using: export DB_PASSWORD='your-password'")
        return None

    try:
        conn = await asyncpg.connect(
            host=db_host,
            database=db_name,
            user=db_user,
            password=db_password,
            timeout=10
        )
        print(f"✓ Connected to database: {db_host}/{db_name}")
        return conn
    except Exception as e:
        print(f"✗ Failed to connect to database: {e}")
        return None


async def fetch_top_matches(conn, limit: int = 20) -> List[Dict[str, Any]]:
    """
    Fetch top N cached results from database.

    Args:
        conn: Database connection
        limit: Number of results to fetch

    Returns:
        List of match results
    """
    query = """
    SELECT
        url,
        result,
        created_at,
        expires_at
    FROM content_cache
    WHERE result IS NOT NULL
    ORDER BY created_at DESC
    LIMIT $1
    """

    try:
        rows = await conn.fetch(query, limit)
        print(f"✓ Fetched {len(rows)} cached results")
        return rows
    except Exception as e:
        print(f"✗ Failed to fetch results: {e}")
        return []


def extract_top_match(result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract top match details from result JSON.

    Args:
        result: Full result JSON from database

    Returns:
        Dictionary with top match details
    """
    matches = result.get('matches', [])

    if not matches:
        return {
            'learning_path': 'No match found',
            'confidence': 0.0,
            'reasoning': 'Content did not meet quality threshold or no suitable matches',
            'match_factors': {}
        }

    # Get the top match (first in list)
    top_match = matches[0]

    return {
        'learning_path': top_match.get('learning_path', 'Unknown'),
        'confidence': top_match.get('confidence', 0.0),
        'reasoning': top_match.get('reasoning', 'No reasoning provided'),
        'match_factors': top_match.get('match_factors', {})
    }


def format_report_text(results: List[Dict[str, Any]]) -> str:
    """
    Format results as text report.

    Args:
        results: List of processed results

    Returns:
        Formatted text report
    """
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
        created_at = result['created_at']

        report.append(f"[{idx}] URL ANALYZED")
        report.append("-" * 100)
        report.append(f"URL: {url}")
        report.append(f"Analyzed: {created_at}")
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
    """
    Format results as Markdown report.

    Args:
        results: List of processed results

    Returns:
        Formatted Markdown report
    """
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
        created_at = result['created_at']

        report.append(f"## {idx}. {top_match['learning_path']}")
        report.append("")
        report.append(f"**URL:** {url}")
        report.append(f"**Confidence:** {top_match['confidence']:.1%}")
        report.append(f"**Analyzed:** {created_at}")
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


def format_report_csv(results: List[Dict[str, Any]]) -> str:
    """
    Format results as CSV.

    Args:
        results: List of processed results

    Returns:
        Formatted CSV report
    """
    import csv
    from io import StringIO

    output = StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow([
        'Index',
        'URL',
        'Top Learning Path',
        'Confidence',
        'Claude Semantic Score',
        'Vector Similarity',
        'Keyword Overlap',
        'Reasoning',
        'Analyzed Date'
    ])

    # Data rows
    for idx, result in enumerate(results, 1):
        top_match = result['top_match']
        factors = top_match['match_factors']

        writer.writerow([
            idx,
            result['url'],
            top_match['learning_path'],
            f"{top_match['confidence']:.3f}",
            f"{factors.get('claude_semantic_score', 0):.3f}",
            f"{factors.get('semantic_similarity', 0):.3f}",
            f"{factors.get('keyword_overlap', 0):.3f}",
            top_match['reasoning'],
            result['created_at']
        ])

    return output.getvalue()


async def generate_report(limit: int = 20, format: str = 'text'):
    """
    Generate match report from database.

    Args:
        limit: Number of URLs to include
        format: Output format ('text', 'markdown', 'csv', or 'all')
    """
    print(f"\nGenerating Match Report...")
    print(f"Format: {format}")
    print(f"Limit: {limit} URLs")
    print("")

    # Connect to database
    conn = await get_database_connection()
    if not conn:
        return

    try:
        # Fetch cached results
        rows = await fetch_top_matches(conn, limit)

        if not rows:
            print("\n⚠ No cached results found in database")
            print("Run some API requests first to populate the cache")
            return

        # Process results
        processed_results = []
        for row in rows:
            result_json = json.loads(row['result']) if isinstance(row['result'], str) else row['result']

            processed_results.append({
                'url': row['url'],
                'top_match': extract_top_match(result_json),
                'created_at': row['created_at'].strftime('%Y-%m-%d %H:%M:%S'),
                'expires_at': row['expires_at'].strftime('%Y-%m-%d %H:%M:%S')
            })

        print(f"✓ Processed {len(processed_results)} results")
        print("")

        # Generate reports
        if format == 'text' or format == 'all':
            report_text = format_report_text(processed_results)
            filename = 'MATCH_REPORT.txt'
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(report_text)
            print(f"✓ Text report saved to: {filename}")
            print("")
            print(report_text)

        if format == 'markdown' or format == 'all':
            report_md = format_report_markdown(processed_results)
            filename = 'MATCH_REPORT.md'
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(report_md)
            print(f"✓ Markdown report saved to: {filename}")

        if format == 'csv' or format == 'all':
            report_csv = format_report_csv(processed_results)
            filename = 'MATCH_REPORT.csv'
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(report_csv)
            print(f"✓ CSV report saved to: {filename}")

        # Summary statistics
        print("")
        print("=" * 100)
        print("SUMMARY STATISTICS")
        print("=" * 100)

        confidences = [r['top_match']['confidence'] for r in processed_results]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0

        print(f"Total URLs: {len(processed_results)}")
        print(f"Average Confidence: {avg_confidence:.1%}")
        print(f"Highest Confidence: {max(confidences):.1%}")
        print(f"Lowest Confidence: {min(confidences):.1%}")
        print(f"URLs with Confidence > 50%: {sum(1 for c in confidences if c > 0.5)}")
        print(f"URLs with Confidence > 70%: {sum(1 for c in confidences if c > 0.7)}")
        print("")

        # Top learning paths
        from collections import Counter
        learning_paths = [r['top_match']['learning_path'] for r in processed_results]
        top_paths = Counter(learning_paths).most_common(5)

        print("TOP 5 MATCHED LEARNING PATHS:")
        for path, count in top_paths:
            print(f"  - {path}: {count} matches ({count/len(processed_results)*100:.1f}%)")

        print("=" * 100)

    finally:
        await conn.close()
        print("\n✓ Database connection closed")


if __name__ == "__main__":
    import sys

    # Parse command line arguments
    limit = 20
    format = 'text'

    if len(sys.argv) > 1:
        try:
            limit = int(sys.argv[1])
        except ValueError:
            print(f"Invalid limit: {sys.argv[1]}, using default: 20")

    if len(sys.argv) > 2:
        format = sys.argv[2].lower()
        if format not in ['text', 'markdown', 'csv', 'all']:
            print(f"Invalid format: {format}, using default: text")
            format = 'text'

    # Run report generation
    asyncio.run(generate_report(limit, format))
