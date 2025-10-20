📸 Export Diagrams to Images (5 minutes)

  You now have 2 landscape HTML files optimized for presentation:

  1. Architecture Diagram

  File: architecture-landscape.html
  Purpose: Show full system architecture and AWS services flow

  2. Claude Innovation Diagram (NEW!)

  File: claude-innovation-landscape.html
  Purpose: Explain the innovation (Traditional vs Claude Semantic Ranking)

  How to Export (Do this for both files):

  For Windows:
  1. Open architecture-landscape.html in your browser (double-click it)
  2. Press F11 to enter fullscreen mode
  3. Press Windows + Shift + S (screenshot tool)
  4. Select the entire diagram
  5. Save as: docs/architecture-diagram.png
  6. Press F11 again to exit fullscreen

  Repeat for:
  1. Open claude-innovation-landscape.html
  2. Same steps
  3. Save as: docs/claude-innovation-diagram.png

  ---
  🎬 Demo Video Recording Guide (following demo-script.md)

  Your 2:30-minute demo structure with these diagrams:

  Timeline:

  [0:00-0:20] Opening & Problem
  - Show educational websites
  - Explain the semantic gap problem

  [0:20-0:50] The Innovation ← Show claude-innovation-landscape.html
  - Display the comparison: 23% vs 74.9%
  - Explain the 3-step process
  - Highlight the 3.3x improvement

  [0:50-1:10] Architecture ← Show architecture-landscape.html
  - Walk through the 4-step workflow
  - Point out AWS services (Step Functions, Bedrock, Aurora)
  - Mention cache hit rate and speedup

  [1:10-1:50] Live Demo ← Switch to terminal
  - Health check
  - First request (cache hit ~3s, show "cached": true)
  - Explain the response: confidence scores, reasoning

  [1:50-2:20] Production Quality
  - Show terminal with test results OR mention metrics
  - 98.6% test pass rate
  - 78% success rate on 50 URLs
  - 83.7% cost reduction

  [2:20-2:30] Closing
  - 3x improvement
  - Production-ready
  - Live API available

  ---
  ✅ Your Terminal Commands for Live Demo

  # Health check (~0.5s)
  curl https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/health

  # Match request (will be cached ~0.24-3s)
  curl -X POST https://58k6czfcq7.execute-api.us-east-1.amazonaws.com/v1/match \
    -H "Content-Type: application/json" \
    -d '{"url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"}'

  Expected response highlights:
  - ✅ "cached": true
  - ✅ "extraction_confidence": 0.95
  - ✅ 3 matches with confidence: 73%, 61%, 59%
  - ✅ "processing_time_ms": ~240-3000
  - ✅ Reasoning for each match

  ---
  📝 Recording Checklist

  Before you hit record:
  - Export both landscape HTML files to PNG
  - Open terminal with clean prompt
  - Test both curl commands work
  - Close unnecessary windows/notifications
  - Enable Do Not Disturb mode
  - Have demo-script.md open for reference
  - Have diagrams ready to display
  - Practice once (10 minutes)

  ---
  🚀 You're Ready!

  All setup is complete:
  - ✅ Dependencies installed
  - ✅ AWS configured
  - ✅ API tested and working
  - ✅ Landscape diagrams created
  - ✅ Demo script ready

  Next action: Export the 2 diagrams to PNG, then record your 2:30 demo video!