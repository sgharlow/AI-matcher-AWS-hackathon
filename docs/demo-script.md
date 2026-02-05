# Demo Video Script (2:30-3:00 duration)

## 📋 **VISUAL ASSETS CHECKLIST**

Before recording, ensure you have these 3 HTML files ready:

1. **learning-paths-showcase.html** - 159 learning paths knowledge base
2. **claude-innovation-landscape.html** - Innovation comparison (Traditional vs Claude)
3. **architecture-landscape.html** - System architecture and AWS services

**Screenshots exported:**

- ✅ docs/learning-paths-overview.png
- ✅ docs/claude-innovation-diagram.png
- ✅ docs/architecture-diagram.png

---

## 🎬 **FULL VIDEO SCRIPT**

### [0:00-0:20] Opening Hook & Problem Statement + Knowledge Base

**[Screen: Show learning-paths-showcase.html - scroll slowly through categories for 5 seconds]**

**Narration:**
"Every day, millions of learners search for educational content across thousands of websites. This system helps navigate 159 curated AI and machine learning learning paths—spanning foundations, deep learning, NLP, computer vision, and specialized topics.

But here's the challenge: search engines can't understand the semantic relationship between content and learning objectives. A PyTorch tutorial might be perfect for 'Deep Learning Fundamentals' but wrong for 'Computer Vision Applications.'

That's why I built an AI-powered Learning Path Matcher using Amazon Bedrock to solve this semantic gap."

---

### [0:20-0:50] The Innovation - Claude Semantic Ranking

**[Screen: Show claude-innovation-landscape.html - full view with side-by-side comparison]**

  Narration:
  "The breakthrough innovation is Claude Semantic Ranking. Traditional vector search and keyword matching can find similar content, but they can't understand nuance and context.

  For example, a PyTorch tutorial on tensors and a Computer Vision course both mention 'neural networks,' but one teaches fundamentals while the other teaches applications.

  Our system uses a two-stage process: First, hybrid search finds the top 10 candidates using vector similarity and keyword matching. Then—and this is the innovation—we send those 10 candidates to Claude Sonnet 4.5, which acts as an expert educational advisor, semantically evaluating each one based on topic alignment, skill progression, and conceptual relevance.

  The final score is 70% from Claude's semantic evaluation, 15% from vectors, and 15% from keywords. This resulted in a 3x improvement—jumping from 23% average confidence with traditional methods to 74.9% confidence across 50 educational URLs, while providing explainable reasoning for each match."

---

### [0:50-1:10] Architecture Overview

**[Screen: Show architecture-landscape.html - full view with 4-step workflow]**

**Narration:**
"The system uses AWS Step Functions to orchestrate four intelligent steps:

Step 1: Check the 30-day cache in Aurora PostgreSQL - 75% cache hit rate means instant responses.

Step 2: If it's a cache miss, Claude Sonnet 4.5 extracts semantic metadata from the URL.

Step 3: Hybrid search finds the top 10 candidates from those 159 learning paths, then Claude Sonnet 4.5 semantically ranks them all based on topic alignment and conceptual relevance.

Step 4: Cache the results for 30 days, enabling an 18.2x speedup.

All powered by Amazon Bedrock, Aurora PostgreSQL with pgvector, and serverless Lambda functions."

---

### [1:10-1:50] Live Demo - Show It Working

**[Screen: Terminal with clean prompt]**

**IMPORTANT: Verified working commands below** ✅

```bash
# Command 1: Health check (~0.5s)
curl https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/health
```

**Narration:**
"Let's see it in action. First, a health check confirms the API is running."

**[Screen: Show JSON response]**

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2025-10-20T...",
  "region": "us-east-1"
}
```

---

```bash
# Command 2: Match request with PyTorch tutorial (cached ~0.24-3s)
curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
  -H "Content-Type: application/json" \
  -d '{"url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"}'
```

**Narration:**
"Now, let's analyze a PyTorch tensor tutorial. Since we've tested this before, it's already cached."

**[Screen: Response appears quickly - highlight these fields]**

**Key Response Fields to Highlight:**

- `"cached": true` - Retrieved from cache
- `"extraction_confidence": 0.95` - Excellent quality content
- `"processing_time_ms": 240` - Ultra-fast cache hit (0.24 seconds)
- `"original_processing_time_ms": 5127` - Original took 5.1 seconds

**[Scroll to matches array]**

**Narration:**
"The system returns three highly relevant matches from the 159 learning paths:

Top match: 'Python Programming for Machine Learning' - 73% confidence

Notice Claude's explainable reasoning: 'PyTorch tensors and NumPy integration are fundamental Python tools for ML, making this essential foundational content.'

The match factors show the Claude semantic score is 95%, combined with 31% vector similarity and 9% keyword overlap to produce the final 73% confidence score."

**[Show all 3 matches briefly]**

**Expected Matches:**

1. Python Programming for Machine Learning - 73%
2. Variational Autoencoders and Generative Models - 61%
3. Video Generation and Manipulation - 59%

---

### [1:50-2:20] Production Quality Evidence

**[Screen: Show architecture-landscape.html bottom metrics section OR learning-paths-showcase.html with stats]**

**Narration:**
"But does it actually work at scale? I built comprehensive validation across five testing phases with 69 total tests:

Phase 1: Quality and features - 95.7% pass rate
Phase 2: Workflow and database - 100% pass rate
Phase 3: Cost and performance - 100% pass rate
Phase 4: Error handling and content diversity - 100% pass rate
Phase 5: Extended validation - 50 diverse AI courses across 14 platforms

Overall: 98.6% test pass rate - 68 out of 69 tests passing."

**[Optional: Briefly show learning-paths-showcase.html highlighting "22 Paths Matched (50-URL Test)"]**

**Key Metrics:**

- Test Pass Rate: 98.6% (68/69 tests)
- Success Rate: 78% (39/50 URLs)
- Average Confidence: 74.9%
- Platforms Validated: 14
- Cost Reduction: 83.7%
- Cache Hit Rate: 75%
- Cache Speedup: 18.2x
- Error Handling: 100% coverage

---

### [2:20-2:35] Cost Efficiency Story

**[Screen: Can stay on architecture-landscape.html or create simple text overlay]**

**Narration:**
"Cost efficiency was critical. Through two-layer optimization—intelligent caching and automatic skip matching for low-quality content—I achieved 83.7% cost reduction.

That's $24.43 per month for 10,000 requests instead of $150. At 100,000 requests? Just $244 instead of $1,500.

This isn't theoretical - it's validated with real AWS Bedrock pricing data from actual API calls."

---

### [2:35-3:00] Closing - Impact & Call to Action

**[Screen: Show architecture-landscape.html one final time, then fade to closing text slide]**

**Narration:**
"This is more than a demo - it's a production-ready AI agent solving a real problem.

The innovation: Using Claude for semantic ranking, not just reasoning - achieving a 3.3x improvement from 23% to 74.9% average confidence.

The quality: 98.6% test pass rate with comprehensive validation across 50 diverse URLs and 14 platforms.

The efficiency: 83.7% cost reduction with proven scalability.

All powered by Amazon Bedrock with Claude Sonnet 4.5 and Titan Embeddings, AWS Step Functions, and Aurora Serverless.

Built for the AWS AI Agent Global Hackathon 2025."

**[Screen: Final text slide]**

```
AI-Powered Learning Path Matcher
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🎯 98.6% Test Pass Rate | 78% Success Rate
🚀 3.3x Confidence Improvement (23% → 74.9%)
💰 83.7% Cost Reduction
⚡ 18.2x Cache Speedup
🌐 159 Learning Paths | 14 Platforms Validated

Live API: https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1
GitHub: https://github.com/sgharlow/AI-matcher-AWS-hackathon

Built with Amazon Bedrock
AWS AI Agent Global Hackathon 2025
```

**[Fade out]**

---

## 📹 **PRODUCTION TIPS**

### **Screen Recording Setup**

1. **Terminal**: Use a clean, high-contrast theme
   
   - Recommended: VS Code integrated terminal or Windows Terminal
   - Font size: At least 16pt for readability
   - Clear any sensitive info from prompt
   - Use `PS1="$ "` for clean bash prompt

2. **Screen Resolution**: Record at 1920x1080 (1080p)

3. **Cursor**: Use a cursor highlighter tool for visibility

4. **Browser**: Chrome or Edge for HTML file display

### **Visual Elements - All Ready!** ✅

You have 3 presentation-ready HTML files:

1. **learning-paths-showcase.html** (0:00-0:20)
   
   - Shows 159 learning paths organized in categories
   - Includes stats dashboard (159 paths, 22 matched, etc.)

2. **claude-innovation-landscape.html** (0:20-0:50)
   
   - Side-by-side comparison: Traditional (23%) vs Innovation (74.9%)
   - 3-step workflow visualization
   - Real example with PyTorch tutorial

3. **architecture-landscape.html** (0:50-1:10)
   
   - 4-step AWS workflow with Step Functions
   - All AWS services labeled
   - Metrics dashboard at bottom

**To display during recording:**

- Double-click HTML file → Opens in default browser
- Press F11 for fullscreen mode
- Easy to switch between files during recording

### **Tools Recommended**

**Screen Recording:**

- **Windows**: OBS Studio (free) or Camtasia
- **Mac**: QuickTime Player (built-in) or OBS Studio (free)
- **Linux**: OBS Studio or SimpleScreenRecorder

**Video Editing:**

- **Simple**: Windows Video Editor, iMovie (Mac)
- **Advanced**: DaVinci Resolve (free, professional)
- **Online**: Kapwing, Clipchamp

**Voiceover:**

- Record in a quiet room
- Use a decent microphone (even earbuds with mic are fine)
- Stand ~6 inches from mic
- Speak clearly at 160-170 words per minute

### **🎬 Pre-Recording Checklist**

**Before you hit record:**

- [ ] **Test all 3 HTML files** - Open each in browser, press F11 to test fullscreen
- [ ] **Test both curl commands** - Verify they work and return expected results
- [ ] **Clean terminal** - Clear history, set simple prompt, increase font size
- [ ] **Close unnecessary apps** - Only browser + terminal needed
- [ ] **Enable Do Not Disturb** - Turn off all notifications
- [ ] **Test microphone** - Record 10 seconds and play back
- [ ] **Test screen recording software** - Make a 30-second test recording
- [ ] **Have script open** - Keep demo-script.md on second monitor or printed
- [ ] **Practice once** - Run through the full demo at least once
- [ ] **Prepare closing slide** - Have final text ready (can be simple text editor)

**Terminal Commands Ready:**

```bash
# Command 1 (verified ✅)
curl https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/health

# Command 2 (verified ✅)
curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
  -H "Content-Type: application/json" \
  -d '{"url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"}'
```

**Files to Have Open:**

- learning-paths-showcase.html (in browser tab 1)
- claude-innovation-landscape.html (in browser tab 2)
- architecture-landscape.html (in browser tab 3)
- Terminal (Git Bash or PowerShell)
- This script (demo-script.md)

---

### **Alternative: AI Voiceover**

If you're not comfortable with voiceover, use AI text-to-speech:

- **ElevenLabs**: Most natural AI voices (free tier available)
- **Amazon Polly**: AWS-native option
- **Google Cloud Text-to-Speech**: High quality

### **Pacing Guide**

| Section            | Duration | Key Points                           | WPM         |
| ------------------ | -------- | ------------------------------------ | ----------- |
| Opening + Database | 20s      | 159 paths, semantic gap problem      | 165         |
| Innovation         | 30s      | 23% → 74.9%, Claude semantic ranking | 160         |
| Architecture       | 20s      | 4-step workflow, AWS services        | 160         |
| Live Demo          | 40s      | Health check, match request, results | 165         |
| Quality Metrics    | 30s      | 98.6% tests, 5 phases, 14 platforms  | 160         |
| Cost + Closing     | 20s      | 83.7% reduction, impact statement    | 165         |
| **Total**          | **2:40** | **~440 words**                       | **165 avg** |

**Tip:** Record at 160-170 words per minute for clear, professional pacing.

---

## 🎯 **KEY MESSAGES TO EMPHASIZE**

For judges evaluating on:

### **1. Technical Execution (50%)**

- ✅ "98.6% test pass rate with 69 comprehensive tests across 5 phases"
- ✅ "Step Functions orchestrating serverless architecture with 4 intelligent steps"
- ✅ "100% error handling coverage across 8 failure scenarios"
- ✅ "Validated across 50 diverse URLs and 14 platforms"
- ✅ "Aurora PostgreSQL with pgvector HNSW indexing for <100ms vector search"

### **2. Value/Impact (20%)**

- ✅ "Solves real problem for millions of online learners navigating 159+ learning paths"
- ✅ "83.7% cost reduction validated with real AWS Bedrock pricing"
- ✅ "Production-ready with 78% success rate on diverse educational content"
- ✅ "3.3x confidence improvement with explainable AI reasoning"
- ✅ "18.2x speedup through intelligent caching"

### **3. Creativity (10%)**

- ✅ "Novel use of Claude for semantic **ranking**, not just reasoning"
- ✅ "3.3x improvement - from 23% to 74.9% average confidence"
- ✅ "Two-layer optimization strategy: caching + skip matching"
- ✅ "Hybrid scoring formula: 70% Claude + 15% Vector + 15% Keyword"

---

## 📝 **QUICK REFERENCE - RECORDING FLOW**

**Timeline:**

1. **[0:00-0:20]** Show `learning-paths-showcase.html` → Explain problem
2. **[0:20-0:50]** Show `claude-innovation-landscape.html` → Explain innovation
3. **[0:50-1:10]** Show `architecture-landscape.html` → Explain architecture
4. **[1:10-1:50]** Terminal → Run health check + match request
5. **[1:50-2:20]** Stay on terminal/architecture → Explain metrics
6. **[2:20-3:00]** Show closing slide → Final impact statement

**Commands to Run (in order):**

```bash
# 1. Health check
curl https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/health

# 2. Match request
curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
  -H "Content-Type: application/json" \
  -d '{"url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"}'
```

**Files to Have Open:**

1. Browser Tab 1: `learning-paths-showcase.html`
2. Browser Tab 2: `claude-innovation-landscape.html`
3. Browser Tab 3: `architecture-landscape.html`
4. Terminal: Git Bash or PowerShell (clean prompt, large font)
5. Reference: This script (`demo-script.md`)

---

## 🎬 **YOU'RE READY TO RECORD!**

**Everything is set up:**

- ✅ 3 presentation-ready HTML files created
- ✅ Terminal commands verified working
- ✅ API tested and healthy
- ✅ Script updated with exact timing and visuals
- ✅ Pre-recording checklist provided

**Next step:** Practice the demo once, then record your 2:30-3:00 minute video! 🚀

---

## 📌 **OPTIONAL: Script Variations**

### **Shorter Version (90 seconds)**

If you need a condensed version:

- Cut opening to 10s (just mention 159 paths)
- Show innovation diagram for 20s
- Skip architecture, go straight to demo (30s)
- Combine metrics + closing (30s)

### **Longer Version (4-5 minutes)**

If you want more detail:

- Add error handling demo (invalid URL)
- Show skip matching feature (low-quality content)
- Include learning-paths-showcase.html in more detail
- Walk through actual JSON response fields
- Demonstrate cache miss vs cache hit comparison
