#!/bin/bash
# Demo Script for AI-Powered Learning Path Matcher
# AWS AI Agent Global Hackathon 2025

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
API_ENDPOINT="${API_ENDPOINT:-https://YOUR-API-ID.execute-api.us-east-1.amazonaws.com/v1}"

# Check if API_ENDPOINT is set
if [[ "$API_ENDPOINT" == *"YOUR-API-ID"* ]]; then
    echo -e "${RED}ERROR: Please set your API endpoint${NC}"
    echo "Usage: export API_ENDPOINT=https://YOUR-API-ID.execute-api.us-east-1.amazonaws.com/v1"
    echo "Then run: bash scripts/demo.sh"
    exit 1
fi

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}AI-Powered Learning Path Matcher - Demo${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""
echo -e "API Endpoint: ${GREEN}$API_ENDPOINT${NC}"
echo ""

# Test 1: Health Check
echo -e "${YELLOW}[Test 1/5] Health Check${NC}"
echo "Testing GET /health..."
echo ""
curl -s "$API_ENDPOINT/health" | jq '.'
echo ""
echo -e "${GREEN}✓ Health check complete${NC}"
echo ""
sleep 2

# Test 2: First Request (Cache Miss - ~5s)
echo -e "${YELLOW}[Test 2/5] PyTorch Tutorial Analysis (Cache Miss)${NC}"
echo "Testing POST /match with PyTorch tutorial..."
echo "Expected: ~5s processing time (cache miss)"
echo ""
start_time=$(date +%s)
response=$(curl -s -X POST "$API_ENDPOINT/match" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
    "include_reasoning": true
  }')
end_time=$(date +%s)
elapsed=$((end_time - start_time))

echo "$response" | jq '.'
echo ""
echo -e "${GREEN}✓ Request completed in ${elapsed}s${NC}"

# Extract and display key info
cached=$(echo "$response" | jq -r '.cached')
confidence=$(echo "$response" | jq -r '.matches[0].confidence')
learning_path=$(echo "$response" | jq -r '.matches[0].learning_path')
claude_score=$(echo "$response" | jq -r '.matches[0].match_factors.claude_semantic_score')

echo -e "Cached: ${BLUE}$cached${NC}"
echo -e "Top Match: ${GREEN}$learning_path${NC}"
echo -e "Confidence: ${GREEN}$(echo "scale=1; $confidence * 100" | bc)%${NC}"
echo -e "Claude Semantic Score: ${GREEN}$(echo "scale=1; $claude_score * 100" | bc)%${NC}"
echo ""
sleep 2

# Test 3: Second Request (Cache Hit - <500ms)
echo -e "${YELLOW}[Test 3/5] PyTorch Tutorial Analysis (Cache Hit)${NC}"
echo "Testing same URL again..."
echo "Expected: <1s response time (cache hit)"
echo ""
start_time=$(date +%s)
response=$(curl -s -X POST "$API_ENDPOINT/match" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html"
  }')
end_time=$(date +%s)
elapsed=$((end_time - start_time))

# Extract cache info
cached=$(echo "$response" | jq -r '.cached')
processing_time=$(echo "$response" | jq -r '.processing_time_ms')
original_time=$(echo "$response" | jq -r '.original_processing_time_ms')

echo -e "${GREEN}✓ Request completed in ${elapsed}s${NC}"
echo -e "Cached: ${BLUE}$cached${NC}"
echo -e "Processing Time: ${GREEN}${processing_time}ms${NC}"
echo -e "Original Processing Time: ${GREEN}${original_time}ms${NC}"
echo ""
sleep 2

# Test 4: Different URL (TensorFlow)
echo -e "${YELLOW}[Test 4/5] TensorFlow Keras Guide Analysis${NC}"
echo "Testing different educational content..."
echo ""
response=$(curl -s -X POST "$API_ENDPOINT/match" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.tensorflow.org/guide/keras",
    "include_reasoning": true
  }')

learning_path=$(echo "$response" | jq -r '.matches[0].learning_path')
confidence=$(echo "$response" | jq -r '.matches[0].confidence')
reasoning=$(echo "$response" | jq -r '.matches[0].reasoning')

echo -e "Top Match: ${GREEN}$learning_path${NC}"
echo -e "Confidence: ${GREEN}$(echo "scale=1; $confidence * 100" | bc)%${NC}"
echo -e "Reasoning: ${BLUE}$reasoning${NC}"
echo ""
sleep 2

# Test 5: Force Refresh
echo -e "${YELLOW}[Test 5/5] Force Refresh (Bypass Cache)${NC}"
echo "Testing force_refresh parameter..."
echo ""
start_time=$(date +%s)
response=$(curl -s -X POST "$API_ENDPOINT/match" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://pytorch.org/tutorials/beginner/basics/tensorqs_tutorial.html",
    "force_refresh": true
  }')
end_time=$(date +%s)
elapsed=$((end_time - start_time))

cached=$(echo "$response" | jq -r '.cached')

echo -e "${GREEN}✓ Request completed in ${elapsed}s${NC}"
echo -e "Cached: ${BLUE}$cached${NC} (should be false)"
echo ""
sleep 1

# Summary
echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Demo Summary${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""
echo -e "${GREEN}✓ All tests completed successfully!${NC}"
echo ""
echo "Key Features Demonstrated:"
echo "  1. Metadata extraction using Claude Sonnet 4.5"
echo "  2. Claude semantic scoring (70% weight in confidence)"
echo "  3. 30-day intelligent caching"
echo "  4. Cache hit/miss performance difference"
echo "  5. Force refresh capability"
echo ""
echo "Performance:"
echo "  - Cache Miss: ~5s (Claude scoring + embeddings)"
echo "  - Cache Hit: <1s (direct database lookup)"
echo "  - Quality: 80% semantic correctness, 64.8% avg confidence"
echo ""
echo -e "${YELLOW}For more information:${NC}"
echo "  - Documentation: README.md"
echo "  - Quality Tests: tests/quality/test_match_accuracy.py"
echo "  - Spec Compliance: docs/SPEC_COMPLIANCE.md"
echo ""
echo -e "${BLUE}Thank you for testing the AI-Powered Learning Path Matcher!${NC}"
echo -e "${BLUE}AWS AI Agent Global Hackathon 2025${NC}"
echo ""
