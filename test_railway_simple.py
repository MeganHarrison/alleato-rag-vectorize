#!/usr/bin/env python3
"""
Simple Railway API Trigger Test

This script manually triggers the Railway API to test document processing
without requiring additional dependencies.
"""

import json
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime
import sys

# Railway API configuration
API_URL = "https://rag-vectorization-api-production.up.railway.app"

def make_request(url, method="GET", data=None, headers=None):
    """Make HTTP request using urllib."""
    if headers is None:
        headers = {}
    
    if data is not None:
        data = json.dumps(data).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return {
                'status_code': response.getcode(),
                'data': json.loads(response.read().decode('utf-8'))
            }
    except urllib.error.HTTPError as e:
        return {
            'status_code': e.code,
            'error': e.read().decode('utf-8') if e.fp else str(e)
        }
    except Exception as e:
        return {
            'status_code': 0,
            'error': str(e)
        }

def test_railway_api():
    """Test the Railway API functionality."""
    
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    
    print("🚀 Testing Railway Vectorization API")
    print(f"API URL: {API_URL}")
    print(f"Timestamp: {timestamp}")
    print("=" * 60)
    
    # 1. Health Check
    print("1. Health Check...")
    health_response = make_request(f"{API_URL}/health")
    
    if health_response['status_code'] == 200:
        health_data = health_response['data']
        print(f"   ✅ API Status: {health_data.get('status', 'unknown')}")
        print(f"   🔍 Service: {health_data.get('service', 'unknown')}")
        print(f"   📊 Database: {health_data.get('checks', {}).get('database_connected', 'unknown')}")
        print(f"   🤖 OpenAI: {health_data.get('checks', {}).get('openai_configured', 'unknown')}")
    else:
        print(f"   ❌ Health check failed: {health_response.get('error', 'Unknown error')}")
        return False
    
    # 2. Test Complete Document Processing
    print("\\n2. Testing Complete Document Processing...")
    
    test_document = {
        'id': f'test-doc-{timestamp}',
        'title': 'Railway API Test Document',
        'content': '''This is a comprehensive test document for the Railway vectorization API. 
        
The document contains several important elements that should trigger insights generation.

Action Items:
- Complete the API testing by end of day
- Review the vectorization results and validate accuracy  
- Schedule follow-up meeting with the development team

Decisions Made:
- Approved the new vectorization pipeline architecture
- Selected OpenAI embeddings over alternatives due to better performance

Risks Identified:
- API rate limiting could impact processing speed
- Database connection timeouts during high load periods

Key Facts:
- Processing time target is under 30 seconds per document
- System supports up to 1536-dimensional embeddings
- Current deployment runs on Railway infrastructure''',
        'project_id': 1,
        'document_type': 'document',
        'metadata': {'test': True, 'automated': True}
    }
    
    process_response = make_request(
        f"{API_URL}/api/process-document",
        method="POST",
        data=test_document
    )
    
    if process_response['status_code'] == 200:
        result = process_response['data']
        print(f"   ✅ Document processing completed successfully!")
        print(f"   📄 Document ID: {result.get('document_id')}")
        print(f"   🧩 Chunks created: {result.get('chunks_created', 0)}")
        print(f"   🔮 Embeddings generated: {result.get('embeddings_generated', 0)}")
        print(f"   💡 Insights generated: {result.get('insights_generated', 0)}")
        
        document_id = result.get('document_id')
        
        # 3. Test Search if document was created
        if document_id:
            print("\\n3. Testing Semantic Search...")
            search_response = make_request(
                f"{API_URL}/api/search",
                method="POST",
                data={
                    'query': 'API testing vectorization',
                    'search_type': 'semantic',
                    'limit': 5
                }
            )
            
            if search_response['status_code'] == 200:
                search_results = search_response['data']
                results_count = len(search_results.get('results', []))
                print(f"   ✅ Semantic search returned {results_count} results")
                
                if results_count > 0:
                    first_result = search_results['results'][0]
                    similarity = first_result.get('similarity', 0)
                    print(f"   🎯 Top result similarity: {similarity:.3f}")
            else:
                print(f"   ❌ Search failed: {search_response.get('error', 'Unknown error')}")
        
    else:
        print(f"   ❌ Document processing failed: {process_response.get('error', 'Unknown error')}")
        return False
    
    # 4. Get Recent Documents
    print("\\n4. Getting Recent Documents...")
    recent_response = make_request(f"{API_URL}/api/documents/recent?limit=3")
    
    if recent_response['status_code'] == 200:
        recent_data = recent_response['data']
        doc_count = len(recent_data.get('documents', []))
        print(f"   ✅ Found {doc_count} recent documents")
    else:
        print(f"   ❌ Failed to get recent documents: {recent_response.get('error', 'Unknown error')}")
    
    print("\\n" + "=" * 60)
    print("🎉 Railway API Test Complete!")
    return True

if __name__ == "__main__":
    try:
        success = test_railway_api()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\\n❌ Test failed with exception: {e}")
        sys.exit(1)
