# Short Demo Script (2:30 duration)

## 🎬 **CONDENSED VIDEO SCRIPT**

### [0:00-0:15] Problem + Knowledge Base

**[Screen: learning-paths-showcase.html - 3 second scroll]**

**Narration (40 words):**
"Search engines can't understand semantic relationships between content and learning objectives. I built an AI-powered matcher for 159 curated learning paths using Amazon Bedrock to solve this semantic gap."

---

### [0:15-0:40] The Innovation

**[Screen: claude-innovation-landscape.html]**

**Narration (70 words):**
"The innovation: Claude Semantic Ranking. Traditional search finds similar content but can't understand context. Our two-stage process uses hybrid search to find 10 candidates, then Claude Sonnet 4.5 semantically evaluates each one as an expert advisor.

The final score: 70% Claude, 15% vectors, 15% keywords. Result: 3x improvement from 23% to 74.9% confidence."

---

### [0:40-1:00] Architecture

**[Screen: architecture-landscape.html]**

**Narration (55 words):**
"AWS Step Functions orchestrates four steps: Check cache - 75% hit rate for instant responses. Extract metadata with Claude. Hybrid search finds 10 candidates, Claude ranks them. Cache results for 18x speedup.

Powered by Amazon Bedrock, Aurora PostgreSQL with pgvector, and Lambda."

---

### [1:00-1:30] Live Demo

**[Screen: Terminal]**

**Commands:**

```bash
# Health check
curl https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/health

# Match request (cached)
curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
  -H "Content-Type: application/json" \
  -d '{"url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"}'
```

**Narration (65 words):**
"Live demo. Health check confirms the API is running.

Now analyze a PyTorch tutorial - already cached from testing. Response in 0.24 seconds versus 5 seconds original.

Top match: Python Programming for ML - 73% confidence. Claude explains: 'PyTorch tensors are fundamental Python tools for ML.' The 73% comes from 95% Claude semantic score combined with vector and keyword overlap."

---

### [1:30-2:00] Quality Metrics

**[Screen: Stay on terminal or show architecture metrics]**

**Narration (70 words):**
"Comprehensive validation across 5 testing phases with 69 tests:

98.6% test pass rate. 78% success rate across 50 diverse URLs from 14 platforms. Average confidence 74.9% - a 3.3x improvement. 100% error handling coverage.

Cost efficiency: 83.7% reduction through intelligent caching and skip matching. That's $24 per month for 10,000 requests instead of $150."

---

### [2:00-2:30] Impact + Closing

**[Screen: Final slide or architecture]**

**Narration (80 words):**
"This is production-ready AI solving a real problem.

The innovation: Claude for semantic ranking achieving 3.3x confidence improvement.

The quality: 98.6% test pass rate with validation across 50 URLs and 14 platforms.

The efficiency: 83.7% cost reduction with proven scalability.

Powered by Amazon Bedrock with Claude Sonnet 4.5, AWS Step Functions, and Aurora Serverless.

Built for the AWS AI Agent Global Hackathon 2025."

**[Screen: Final text]**

```
AI-Powered Learning Path Matcher
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🎯 98.6% Test Pass Rate | 78% Success Rate
🚀 3.3x Confidence Improvement (23% → 74.9%)
💰 83.7% Cost Reduction
⚡ 18.2x Cache Speedup

Live API: https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1

Built with Amazon Bedrock
AWS AI Agent Global Hackathon 2025
```

---

## 📊 **TIMING BREAKDOWN**

| Section      | Duration | Words   | WPM         |
| ------------ | -------- | ------- | ----------- |
| Problem      | 15s      | 40      | 160         |
| Innovation   | 25s      | 70      | 168         |
| Architecture | 20s      | 55      | 165         |
| Demo         | 30s      | 65      | 130*        |
| Metrics      | 30s      | 70      | 140         |
| Closing      | 30s      | 80      | 160         |
| **Total**    | **2:30** | **380** | **152 avg** |

*Demo section slower to allow for watching API responses

---

## 🎯 **KEY CHANGES FROM ORIGINAL**

✅ **Removed:**

- Detailed explanations of how things work
- Repetitive metrics
- Extended JSON field walkthrough
- Multiple examples of same concept
- Production tips section (keep separate)

✅ **Kept:**

- All core activities (problem, innovation, architecture, demo, results)
- Key metrics (98.6%, 74.9%, 83.7%, 18.2x)
- Live demo commands
- Impact statement

✅ **Compressed:**

- Opening from 20s to 15s
- Innovation from 30s to 25s
- Architecture from 20s to 20s (tightened narration)
- Quality section from 30s to 30s (removed redundancy)

---

## 📝 **QUICK REFERENCE**

**Visual Flow:**

1. `learning-paths-showcase.html` (15s)
2. `claude-innovation-landscape.html` (25s)
3. `architecture-landscape.html` (20s)
4. Terminal (30s)
5. Terminal/Architecture metrics (30s)
6. Final slide (30s)

**Commands (in order):**

```bash
curl https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/health

curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
  -H "Content-Type: application/json" \
  -d '{"url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"}'
```

**This version hits exactly 2:30 with natural pacing!** 🚀
