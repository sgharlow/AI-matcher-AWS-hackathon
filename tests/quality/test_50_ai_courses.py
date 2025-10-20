"""
Comprehensive 50 AI Course URL Validation Test

This test validates the API against 50 popular, well-known AI/ML courses
from diverse platforms to:
1. Expand semantic validation beyond the original 5 URLs
2. Test learning path coverage across all 159 paths
3. Validate system performance and quality at scale
4. Identify any patterns in successful vs unsuccessful matches

Test Platforms:
- PyTorch (5 URLs)
- TensorFlow (5 URLs)
- Hugging Face (4 URLs)
- Scikit-learn (4 URLs)
- Kaggle Learn (5 URLs)
- Google (3 URLs)
- Coursera (8 URLs)
- MIT OpenCourseWare (4 URLs)
- Stanford (4 URLs)
- Fast.ai (3 URLs)
- Udacity (3 URLs)
- Other platforms (2 URLs)
"""

import requests
import time
import json
from typing import List, Dict, Any
from collections import Counter, defaultdict

# API Configuration
API_ENDPOINT = "https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1"
MATCH_URL = f"{API_ENDPOINT}/match"

# 50 Diverse AI Course URLs
COURSE_URLS = [
    # PyTorch Official Tutorials (5)
    {
        "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
        "platform": "PyTorch",
        "topic": "Tensors/Fundamentals",
        "expected_categories": ["Deep Learning", "Neural Networks", "Python", "Scientific Computing"]
    },
    {
        "url": "https://pytorch.org/tutorials/beginner/blitz/neural_networks_tutorial.html",
        "platform": "PyTorch",
        "topic": "Neural Networks",
        "expected_categories": ["Neural Networks", "Deep Learning", "Model Architecture"]
    },
    {
        "url": "https://pytorch.org/tutorials/beginner/blitz/cifar10_tutorial.html",
        "platform": "PyTorch",
        "topic": "Image Classification/CNN",
        "expected_categories": ["Computer Vision", "CNN", "Image Classification"]
    },
    {
        "url": "https://pytorch.org/tutorials/beginner/basics/buildmodel_tutorial.html",
        "platform": "PyTorch",
        "topic": "Building Models",
        "expected_categories": ["Neural Networks", "Model Architecture", "Deep Learning"]
    },
    {
        "url": "https://pytorch.org/tutorials/beginner/pytorch_with_examples.html",
        "platform": "PyTorch",
        "topic": "PyTorch Examples",
        "expected_categories": ["Deep Learning", "Python", "Neural Networks"]
    },

    # TensorFlow Official Tutorials (5)
    {
        "url": "https://www.tensorflow.org/tutorials/keras/text_classification",
        "platform": "TensorFlow",
        "topic": "Text Classification",
        "expected_categories": ["NLP", "Text Classification", "Sentiment Analysis"]
    },
    {
        "url": "https://www.tensorflow.org/tutorials/keras/classification",
        "platform": "TensorFlow",
        "topic": "Basic Classification",
        "expected_categories": ["Supervised Learning", "Classification", "Neural Networks"]
    },
    {
        "url": "https://www.tensorflow.org/tutorials/images/cnn",
        "platform": "TensorFlow",
        "topic": "Convolutional Neural Networks",
        "expected_categories": ["CNN", "Computer Vision", "Image Processing"]
    },
    {
        "url": "https://www.tensorflow.org/tutorials/text/word_embeddings",
        "platform": "TensorFlow",
        "topic": "Word Embeddings",
        "expected_categories": ["NLP", "Embeddings", "Word Vectors"]
    },
    {
        "url": "https://www.tensorflow.org/tutorials/keras/regression",
        "platform": "TensorFlow",
        "topic": "Regression",
        "expected_categories": ["Regression", "Supervised Learning", "Neural Networks"]
    },

    # Hugging Face Courses (4)
    {
        "url": "https://huggingface.co/learn/nlp-course/chapter1/1",
        "platform": "Hugging Face",
        "topic": "NLP Course Introduction",
        "expected_categories": ["NLP", "Transformers", "Language Models"]
    },
    {
        "url": "https://huggingface.co/learn/nlp-course/chapter2/1",
        "platform": "Hugging Face",
        "topic": "Using Transformers",
        "expected_categories": ["Transformers", "NLP", "Attention Mechanisms"]
    },
    {
        "url": "https://huggingface.co/learn/nlp-course/chapter3/1",
        "platform": "Hugging Face",
        "topic": "Fine-tuning Models",
        "expected_categories": ["Fine-Tuning", "Transfer Learning", "NLP"]
    },
    {
        "url": "https://huggingface.co/learn/nlp-course/chapter7/1",
        "platform": "Hugging Face",
        "topic": "Main NLP Tasks",
        "expected_categories": ["NLP", "Text Classification", "Named Entity Recognition"]
    },

    # Scikit-learn Documentation (4)
    {
        "url": "https://scikit-learn.org/stable/modules/tree.html",
        "platform": "Scikit-learn",
        "topic": "Decision Trees",
        "expected_categories": ["Decision Trees", "Tree-Based Methods", "Supervised Learning"]
    },
    {
        "url": "https://scikit-learn.org/stable/supervised_learning.html",
        "platform": "Scikit-learn",
        "topic": "Supervised Learning",
        "expected_categories": ["Supervised Learning", "Classification", "Regression"]
    },
    {
        "url": "https://scikit-learn.org/stable/modules/ensemble.html",
        "platform": "Scikit-learn",
        "topic": "Ensemble Methods",
        "expected_categories": ["Ensemble Methods", "Random Forests", "Boosting"]
    },
    {
        "url": "https://scikit-learn.org/stable/modules/clustering.html",
        "platform": "Scikit-learn",
        "topic": "Clustering",
        "expected_categories": ["Clustering", "Unsupervised Learning", "K-Means"]
    },

    # Kaggle Learn (5)
    {
        "url": "https://www.kaggle.com/learn/intro-to-machine-learning",
        "platform": "Kaggle",
        "topic": "Intro to ML",
        "expected_categories": ["Machine Learning", "Supervised Learning", "Fundamentals"]
    },
    {
        "url": "https://www.kaggle.com/learn/intro-to-deep-learning",
        "platform": "Kaggle",
        "topic": "Intro to Deep Learning",
        "expected_categories": ["Deep Learning", "Neural Networks", "Keras"]
    },
    {
        "url": "https://www.kaggle.com/learn/python",
        "platform": "Kaggle",
        "topic": "Python",
        "expected_categories": ["Python", "Programming", "Data Science"]
    },
    {
        "url": "https://www.kaggle.com/learn/pandas",
        "platform": "Kaggle",
        "topic": "Pandas",
        "expected_categories": ["Pandas", "Data Analysis", "Python"]
    },
    {
        "url": "https://www.kaggle.com/learn/intro-to-sql",
        "platform": "Kaggle",
        "topic": "SQL",
        "expected_categories": ["SQL", "Databases", "Data Engineering"]
    },

    # Google Courses (3)
    {
        "url": "https://developers.google.com/machine-learning/crash-course",
        "platform": "Google",
        "topic": "ML Crash Course",
        "expected_categories": ["Machine Learning", "Fundamentals", "TensorFlow"]
    },
    {
        "url": "https://developers.google.com/machine-learning/crash-course/ml-intro",
        "platform": "Google",
        "topic": "ML Introduction",
        "expected_categories": ["Machine Learning", "Linear Regression", "Fundamentals"]
    },
    {
        "url": "https://cloud.google.com/learn/training/machinelearning-ai",
        "platform": "Google Cloud",
        "topic": "ML & AI Training",
        "expected_categories": ["Machine Learning", "Cloud AI", "Production ML"]
    },

    # Coursera Courses (8)
    {
        "url": "https://www.coursera.org/learn/machine-learning",
        "platform": "Coursera",
        "topic": "Andrew Ng ML Course",
        "expected_categories": ["Machine Learning", "Supervised Learning", "Neural Networks"]
    },
    {
        "url": "https://www.coursera.org/specializations/deep-learning",
        "platform": "Coursera",
        "topic": "Deep Learning Specialization",
        "expected_categories": ["Deep Learning", "Neural Networks", "CNN", "RNN"]
    },
    {
        "url": "https://www.coursera.org/learn/neural-networks-deep-learning",
        "platform": "Coursera",
        "topic": "Neural Networks and Deep Learning",
        "expected_categories": ["Neural Networks", "Deep Learning", "Backpropagation"]
    },
    {
        "url": "https://www.coursera.org/learn/convolutional-neural-networks",
        "platform": "Coursera",
        "topic": "Convolutional Neural Networks",
        "expected_categories": ["CNN", "Computer Vision", "Image Recognition"]
    },
    {
        "url": "https://www.coursera.org/learn/nlp-sequence-models",
        "platform": "Coursera",
        "topic": "Sequence Models",
        "expected_categories": ["RNN", "LSTM", "NLP", "Sequence Models"]
    },
    {
        "url": "https://www.coursera.org/specializations/natural-language-processing",
        "platform": "Coursera",
        "topic": "NLP Specialization",
        "expected_categories": ["NLP", "Text Processing", "Language Models"]
    },
    {
        "url": "https://www.coursera.org/learn/machine-learning-projects",
        "platform": "Coursera",
        "topic": "Structuring ML Projects",
        "expected_categories": ["ML Engineering", "MLOps", "Project Management"]
    },
    {
        "url": "https://www.coursera.org/learn/ai-for-everyone",
        "platform": "Coursera",
        "topic": "AI for Everyone",
        "expected_categories": ["AI Fundamentals", "Business AI", "AI Strategy"]
    },

    # MIT OpenCourseWare (4)
    {
        "url": "https://ocw.mit.edu/courses/6-034-artificial-intelligence-fall-2010/",
        "platform": "MIT OCW",
        "topic": "Artificial Intelligence",
        "expected_categories": ["AI", "Search Algorithms", "Machine Learning"]
    },
    {
        "url": "https://ocw.mit.edu/courses/6-867-machine-learning-fall-2006/",
        "platform": "MIT OCW",
        "topic": "Machine Learning",
        "expected_categories": ["Machine Learning", "Statistical Learning", "Algorithms"]
    },
    {
        "url": "https://ocw.mit.edu/courses/res-6-013-ai-101-fall-2021/",
        "platform": "MIT OCW",
        "topic": "AI 101",
        "expected_categories": ["AI Fundamentals", "Introduction to AI"]
    },
    {
        "url": "https://ocw.mit.edu/courses/res-ll-005-mathematics-of-big-data-and-machine-learning-january-iap-2020/",
        "platform": "MIT OCW",
        "topic": "Math of Big Data & ML",
        "expected_categories": ["Linear Algebra", "Statistics", "Mathematics"]
    },

    # Stanford Courses (4)
    {
        "url": "https://online.stanford.edu/courses/cs229-machine-learning",
        "platform": "Stanford",
        "topic": "CS229 Machine Learning",
        "expected_categories": ["Machine Learning", "Supervised Learning", "Unsupervised Learning"]
    },
    {
        "url": "https://cs230.stanford.edu/",
        "platform": "Stanford",
        "topic": "CS230 Deep Learning",
        "expected_categories": ["Deep Learning", "Neural Networks", "CNN", "RNN"]
    },
    {
        "url": "https://online.stanford.edu/courses/soe-ymls-machine-learning-specialization",
        "platform": "Stanford",
        "topic": "ML Specialization",
        "expected_categories": ["Machine Learning", "Supervised Learning", "Advanced ML"]
    },
    {
        "url": "https://ai.stanford.edu/courses/",
        "platform": "Stanford",
        "topic": "Stanford AI Lab Courses",
        "expected_categories": ["AI", "Machine Learning", "Computer Vision", "NLP"]
    },

    # Fast.ai (3)
    {
        "url": "https://course.fast.ai/",
        "platform": "Fast.ai",
        "topic": "Practical Deep Learning",
        "expected_categories": ["Deep Learning", "Computer Vision", "NLP", "PyTorch"]
    },
    {
        "url": "https://course.fast.ai/Lessons/lesson1.html",
        "platform": "Fast.ai",
        "topic": "Lesson 1: Getting Started",
        "expected_categories": ["Deep Learning", "Image Classification", "Transfer Learning"]
    },
    {
        "url": "https://course.fast.ai/Lessons/part2.html",
        "platform": "Fast.ai",
        "topic": "Part 2: Advanced Topics",
        "expected_categories": ["Deep Learning", "Advanced ML", "Model Training"]
    },

    # Udacity (3)
    {
        "url": "https://www.udacity.com/course/deep-learning-topics-with-computer-vision-and-nlp--cd0387",
        "platform": "Udacity",
        "topic": "DL with CV & NLP",
        "expected_categories": ["Deep Learning", "Computer Vision", "NLP", "CNN"]
    },
    {
        "url": "https://www.udacity.com/course/aws-machine-learning-engineer-nanodegree--nd189",
        "platform": "Udacity",
        "topic": "AWS ML Engineer",
        "expected_categories": ["ML Engineering", "MLOps", "Cloud ML", "Production ML"]
    },
    {
        "url": "https://www.udacity.com/school/artificial-intelligence",
        "platform": "Udacity",
        "topic": "AI School",
        "expected_categories": ["AI", "Machine Learning", "Deep Learning"]
    },

    # Other Platforms (2)
    {
        "url": "https://www.datacamp.com/courses/introduction-to-deep-learning-with-pytorch",
        "platform": "DataCamp",
        "topic": "Intro to DL with PyTorch",
        "expected_categories": ["Deep Learning", "PyTorch", "Neural Networks"]
    },
    {
        "url": "https://www.fast.ai/posts/2022-07-21-dl-coders-22.html",
        "platform": "Fast.ai Blog",
        "topic": "Deep Learning for Coders 2022",
        "expected_categories": ["Deep Learning", "Computer Vision", "NLP"]
    },
]


class ComprehensiveTestResults:
    """Track comprehensive test results with detailed analytics."""

    def __init__(self):
        self.total_tested = 0
        self.successful = 0
        self.failed = 0
        self.skipped = 0

        self.results = []
        self.learning_paths_seen = Counter()
        self.confidence_by_platform = defaultdict(list)
        self.response_times = []
        self.extraction_confidences = []

        self.errors = []

    def record_result(self, course: Dict, response_data: Dict, response_time: float, error: str = None):
        """Record a single test result."""
        self.total_tested += 1

        result = {
            "url": course["url"],
            "platform": course["platform"],
            "topic": course["topic"],
            "response_time": response_time,
            "error": error
        }

        if error:
            self.failed += 1
            self.errors.append(f"{course['platform']} - {course['topic']}: {error}")
            result["status"] = "FAILED"
        elif not response_data:
            self.skipped += 1
            result["status"] = "SKIPPED"
        else:
            # Parse response
            matches = response_data.get("matches", [])
            metadata = response_data.get("metadata", {})

            if not matches:
                # Skip matching case
                self.skipped += 1
                result["status"] = "SKIPPED"
                result["extraction_confidence"] = metadata.get("extraction_confidence", 0)
                self.extraction_confidences.append(result["extraction_confidence"])
            else:
                self.successful += 1
                result["status"] = "SUCCESS"

                # Extract match details
                top_match = matches[0]
                result["top_match"] = top_match.get("learning_path")
                result["confidence"] = top_match.get("confidence", 0)
                result["match_count"] = len(matches)
                result["extraction_confidence"] = metadata.get("extraction_confidence", 1.0)

                # Track statistics
                self.learning_paths_seen[result["top_match"]] += 1
                self.confidence_by_platform[course["platform"]].append(result["confidence"])
                self.extraction_confidences.append(result["extraction_confidence"])

                # Store all matches
                result["all_matches"] = [
                    {
                        "learning_path": m.get("learning_path"),
                        "confidence": m.get("confidence"),
                    }
                    for m in matches
                ]

        self.response_times.append(response_time)
        self.results.append(result)

    def print_summary(self):
        """Print comprehensive test summary."""
        print("\n" + "=" * 100)
        print(" COMPREHENSIVE 50 AI COURSE URL TEST - RESULTS SUMMARY ".center(100, "="))
        print("=" * 100)

        # Overall Stats
        print(f"\n{'OVERALL STATISTICS':<50}")
        print("-" * 100)
        print(f"Total URLs Tested: {self.total_tested}")
        print(f"Successful Matches: {self.successful} ({100*self.successful/self.total_tested:.1f}%)")
        print(f"Skipped (Low Extraction): {self.skipped} ({100*self.skipped/self.total_tested:.1f}%)")
        print(f"Failed (Errors): {self.failed} ({100*self.failed/self.total_tested:.1f}%)")

        # Response Time Stats
        if self.response_times:
            print(f"\n{'PERFORMANCE METRICS':<50}")
            print("-" * 100)
            avg_time = sum(self.response_times) / len(self.response_times)
            min_time = min(self.response_times)
            max_time = max(self.response_times)
            print(f"Average Response Time: {avg_time:.2f}s")
            print(f"Response Time Range: {min_time:.2f}s - {max_time:.2f}s")

            # Separate cache hits vs misses (estimate: <2s = cache hit)
            cache_hits = [t for t in self.response_times if t < 2.0]
            cache_misses = [t for t in self.response_times if t >= 2.0]
            print(f"Estimated Cache Hits: {len(cache_hits)} ({100*len(cache_hits)/len(self.response_times):.1f}%)")
            if cache_hits:
                print(f"  Avg Cache Hit Time: {sum(cache_hits)/len(cache_hits):.2f}s")
            if cache_misses:
                print(f"  Avg Cache Miss Time: {sum(cache_misses)/len(cache_misses):.2f}s")

        # Confidence Stats
        successful_results = [r for r in self.results if r["status"] == "SUCCESS"]
        if successful_results:
            confidences = [r["confidence"] for r in successful_results]
            print(f"\n{'CONFIDENCE SCORE ANALYSIS':<50}")
            print("-" * 100)
            print(f"Average Confidence: {sum(confidences)/len(confidences):.1%}")
            print(f"Confidence Range: {min(confidences):.1%} - {max(confidences):.1%}")
            print(f"Scores > 50%: {sum(1 for c in confidences if c > 0.5)} ({100*sum(1 for c in confidences if c > 0.5)/len(confidences):.1f}%)")
            print(f"Scores > 40%: {sum(1 for c in confidences if c > 0.4)} ({100*sum(1 for c in confidences if c > 0.4)/len(confidences):.1f}%)")
            print(f"Scores > 30%: {sum(1 for c in confidences if c > 0.3)} ({100*sum(1 for c in confidences if c > 0.3)/len(confidences):.1f}%)")

        # Extraction Confidence
        if self.extraction_confidences:
            print(f"\n{'EXTRACTION CONFIDENCE ANALYSIS':<50}")
            print("-" * 100)
            avg_extraction = sum(self.extraction_confidences) / len(self.extraction_confidences)
            print(f"Average Extraction Confidence: {avg_extraction:.1%}")
            low_extraction = sum(1 for e in self.extraction_confidences if e < 0.3)
            print(f"Low Extraction (<0.3): {low_extraction} ({100*low_extraction/len(self.extraction_confidences):.1f}%)")

        # Learning Path Coverage
        print(f"\n{'LEARNING PATH COVERAGE':<50}")
        print("-" * 100)
        print(f"Unique Learning Paths Matched: {len(self.learning_paths_seen)}/159")
        print(f"Coverage: {100*len(self.learning_paths_seen)/159:.1f}%")
        print(f"\nTop 10 Most Frequently Matched Paths:")
        for path, count in self.learning_paths_seen.most_common(10):
            print(f"  {count:2}x - {path}")

        # Platform Breakdown
        print(f"\n{'RESULTS BY PLATFORM':<50}")
        print("-" * 100)
        platform_stats = defaultdict(lambda: {"total": 0, "success": 0, "skip": 0, "fail": 0})
        for result in self.results:
            platform = result["platform"]
            platform_stats[platform]["total"] += 1
            if result["status"] == "SUCCESS":
                platform_stats[platform]["success"] += 1
            elif result["status"] == "SKIPPED":
                platform_stats[platform]["skip"] += 1
            else:
                platform_stats[platform]["fail"] += 1

        print(f"{'Platform':<20} {'Total':<8} {'Success':<10} {'Skipped':<10} {'Failed':<10} {'Avg Conf':<12}")
        print("-" * 100)
        for platform in sorted(platform_stats.keys()):
            stats = platform_stats[platform]
            avg_conf = (sum(self.confidence_by_platform[platform]) / len(self.confidence_by_platform[platform])
                       if self.confidence_by_platform[platform] else 0)
            print(f"{platform:<20} {stats['total']:<8} {stats['success']:<10} {stats['skip']:<10} "
                  f"{stats['fail']:<10} {avg_conf:.1%}")

        # Errors
        if self.errors:
            print(f"\n{'ERRORS ENCOUNTERED':<50}")
            print("-" * 100)
            for error in self.errors[:10]:  # Show first 10 errors
                print(f"  - {error}")
            if len(self.errors) > 10:
                print(f"  ... and {len(self.errors) - 10} more errors")

        print("\n" + "=" * 100)

        # Quality Assessment
        if self.total_tested > 0:
            success_rate = self.successful / self.total_tested
            if successful_results:
                avg_confidence = sum(r["confidence"] for r in successful_results) / len(successful_results)
            else:
                avg_confidence = 0

            print(f"\n{'QUALITY ASSESSMENT':<50}")
            print("-" * 100)
            if success_rate >= 0.7 and avg_confidence >= 0.4:
                print("STATUS: [PASS] EXCELLENT - System performs well across diverse content")
                print(f"  - {100*success_rate:.1f}% success rate (target: >70%)")
                print(f"  - {avg_confidence:.1%} average confidence (target: >40%)")
                print(f"  - {len(self.learning_paths_seen)} unique paths covered (of 159)")
            elif success_rate >= 0.5 and avg_confidence >= 0.3:
                print("STATUS: [WARN] ACCEPTABLE - Meets minimum quality bar")
                print(f"  - {100*success_rate:.1f}% success rate")
                print(f"  - {avg_confidence:.1%} average confidence")
            else:
                print("STATUS: [FAIL] NEEDS IMPROVEMENT - Below acceptable quality")
                print(f"  - {100*success_rate:.1f}% success rate (needs >50%)")
                print(f"  - {avg_confidence:.1%} average confidence (needs >30%)")

        print("=" * 100 + "\n")

    def save_detailed_results(self, filepath: str):
        """Save detailed results to JSON file."""
        with open(filepath, 'w') as f:
            json.dump({
                "summary": {
                    "total_tested": self.total_tested,
                    "successful": self.successful,
                    "skipped": self.skipped,
                    "failed": self.failed,
                    "unique_paths_covered": len(self.learning_paths_seen),
                    "avg_confidence": sum(r["confidence"] for r in self.results if r["status"] == "SUCCESS") / self.successful if self.successful > 0 else 0,
                    "avg_response_time": sum(self.response_times) / len(self.response_times) if self.response_times else 0,
                },
                "learning_paths_coverage": dict(self.learning_paths_seen),
                "detailed_results": self.results,
                "errors": self.errors
            }, f, indent=2)
        print(f"Detailed results saved to: {filepath}")


def test_50_courses():
    """Run comprehensive test against 50 AI course URLs."""
    results = ComprehensiveTestResults()

    print("=" * 100)
    print(" COMPREHENSIVE 50 AI COURSE URL TEST ".center(100, "="))
    print("=" * 100)
    print(f"\nTesting API: {API_ENDPOINT}")
    print(f"Total URLs to test: {len(COURSE_URLS)}")
    print(f"Platforms covered: {len(set(c['platform'] for c in COURSE_URLS))}")
    print("\nStarting tests...\n")
    print("=" * 100)

    for i, course in enumerate(COURSE_URLS, 1):
        print(f"\n[{i}/{len(COURSE_URLS)}] Testing: {course['platform']} - {course['topic']}")
        print(f"URL: {course['url']}")

        start_time = time.time()

        try:
            response = requests.post(
                MATCH_URL,
                json={"url": course['url'], "force_refresh": False},  # Use cache when available
                timeout=120
            )

            response_time = time.time() - start_time

            if response.status_code != 200:
                error = f"HTTP {response.status_code}: {response.text[:150]}"
                print(f"  [FAIL] {error}")
                results.record_result(course, None, response_time, error)
                continue

            data = response.json()
            matches = data.get("matches", [])

            if not matches:
                print(f"  [SKIP] Low extraction confidence (skip matching)")
                results.record_result(course, data, response_time)
            else:
                top_match = matches[0]
                confidence = top_match.get("confidence", 0)
                learning_path = top_match.get("learning_path")

                print(f"  [PASS] {learning_path} ({confidence:.1%})")
                print(f"  Response time: {response_time:.2f}s | Matches: {len(matches)}")
                results.record_result(course, data, response_time)

        except requests.Timeout:
            response_time = time.time() - start_time
            error = f"Timeout after {response_time:.1f}s"
            print(f"  [FAIL] {error}")
            results.record_result(course, None, response_time, error)

        except Exception as e:
            response_time = time.time() - start_time
            error = str(e)
            print(f"  [FAIL] {error}")
            results.record_result(course, None, response_time, error)

        # Small delay to avoid overwhelming the API
        time.sleep(0.5)

    # Print summary
    results.print_summary()

    # Save detailed results
    output_file = "test_50_courses_results.json"
    results.save_detailed_results(output_file)

    return results


if __name__ == "__main__":
    results = test_50_courses()

    # Exit with appropriate code
    if results.failed > 0:
        exit(1)
    else:
        exit(0)
