#!/bin/bash

# Quick test script for Railway API functionality
# Tests document processing, vectorization, and insights generation

set -e

API_URL="${RAILWAY_API_URL:-https://rag-vectorization-api-production.up.railway.app}"
TIMESTAMP=$(date +"%Y%m%d-%H%M%S")

echo "🚀 Testing Railway Vectorization API"
echo "API URL: $API_URL"
echo "Timestamp: $TIMESTAMP"
echo "=" * 60

# 1. Health Check
echo "1. Health Check..."
curl -s "$API_URL/health" | jq '.'
echo ""

# 2. Test Complete Document Processing
echo "2. Testing Complete Document Processing..."
RESPONSE=$(curl -s -X POST "$API_URL/api/process-document" \
  -H "Content-Type: application/json" \
  -d '{
    "id": "test-doc-'$TIMESTAMP'",
    "title": "Railway API Test Document",
    "content": "This is a comprehensive test document for the Railway vectorization API. The document contains several important elements that should trigger insights generation. Action Items: Complete the API testing by end of day, Review the vectorization results and validate accuracy, Schedule follow-up meeting with the development team. Decisions Made: Approved the new vectorization pipeline architecture, Selected OpenAI embeddings over alternatives due to better performance. Risks Identified: API rate limiting could impact processing speed, Database connection timeouts during high load periods. Key Facts: Processing time target is under 30 seconds per document, System supports up to 1536-dimensional embeddings, Current deployment runs on Railway infrastructure.",
    "project_id": 1,
    "document_type": "document",
    "metadata": {"test": true, "automated": true}
  }')

echo "$RESPONSE" | jq '.'
echo ""

# Extract document ID for further testing
DOCUMENT_ID=$(echo "$RESPONSE" | jq -r '.document_id // empty')

if [ -n "$DOCUMENT_ID" ]; then
    echo "✅ Document created successfully: $DOCUMENT_ID"
    
    # 3. Test Search
    echo ""
    echo "3. Testing Semantic Search..."
    curl -s -X POST "$API_URL/api/search" \
      -H "Content-Type: application/json" \
      -d '{
        "query": "API testing vectorization",
        "search_type": "semantic",
        "limit": 5
      }' | jq '.'
    
    echo ""
    echo "4. Testing Keyword Search..."
    curl -s -X POST "$API_URL/api/search" \
      -H "Content-Type: application/json" \
      -d '{
        "query": "Railway",
        "search_type": "keyword", 
        "limit": 3
      }' | jq '.'
    
else
    echo "❌ Document creation failed"
fi

# 5. Get Recent Documents
echo ""
echo "5. Getting Recent Documents..."
curl -s "$API_URL/api/documents/recent?limit=3" | jq '.'

# 6. Get Pending Documents
echo ""
echo "6. Getting Pending Documents..."
curl -s "$API_URL/api/documents/pending?limit=5" | jq '.'

echo ""
echo "=" * 60
echo "🎉 Railway API Test Complete!"

# Check if jq is available, if not provide alternative
if ! command -v jq &> /dev/null; then
    echo ""
    echo "Note: Install 'jq' for better JSON formatting: brew install jq"
fi
