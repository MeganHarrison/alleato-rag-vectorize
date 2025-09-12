"""
Document Processing Script for Railway API

This script can be used to test document processing through the Railway API
and also serves as a webhook handler for Supabase database triggers.
"""

import os
import sys
import json
import asyncio
import requests
from typing import Dict, Any, Optional
from datetime import datetime

# Railway API configuration
RAILWAY_API_URL = os.getenv('RAILWAY_VECTORIZATION_API_URL', 'https://rag-vectorization-api-production.up.railway.app')

class DocumentProcessor:
    """Process documents through the Railway API."""
    
    def __init__(self, api_url: str = RAILWAY_API_URL):
        self.api_url = api_url.rstrip('/')
    
    def create_document(self, document_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a document via Railway API."""
        try:
            response = requests.post(
                f"{self.api_url}/api/documents",
                json=document_data,
                headers={'Content-Type': 'application/json'},
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                raise Exception(f"API error: {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"Document creation failed: {e}")
            raise e
    
    def process_document_complete(self, document_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process document completely (create, vectorize, extract insights)."""
        try:
            response = requests.post(
                f"{self.api_url}/api/process-document",
                json=document_data,
                headers={'Content-Type': 'application/json'},
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                raise Exception(f"API error: {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"Document processing failed: {e}")
            raise e
    
    def vectorize_document(self, document_id: str, force_revectorize: bool = False) -> Dict[str, Any]:
        """Vectorize a document via Railway API."""
        try:
            response = requests.post(
                f"{self.api_url}/api/vectorize",
                json={
                    'document_id': document_id,
                    'force_revectorize': force_revectorize,
                    'use_intelligent_chunking': True
                },
                headers={'Content-Type': 'application/json'},
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                raise Exception(f"API error: {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"Vectorization failed: {e}")
            raise e
    
    def extract_insights(self, document_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract insights from a document via Railway API."""
        try:
            response = requests.post(
                f"{self.api_url}/api/extract-insights",
                json={
                    'document_id': document_data['id'],
                    'project_id': document_data['project_id'],
                    'title': document_data['title'],
                    'content': document_data['content']
                },
                headers={'Content-Type': 'application/json'},
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                raise Exception(f"API error: {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"Insights extraction failed: {e}")
            raise e
    
    def health_check(self) -> Dict[str, Any]:
        """Check Railway API health."""
        try:
            response = requests.get(
                f"{self.api_url}/health",
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return {'status': 'error', 'message': f'HTTP {response.status_code}'}
                
        except Exception as e:
            return {'status': 'error', 'message': str(e)}

def process_supabase_webhook(webhook_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Process webhook from Supabase when a document is inserted.
    
    Expected webhook payload:
    {
        "type": "INSERT",
        "table": "documents", 
        "record": {
            "id": "document-uuid",
            "title": "Document Title",
            "content": "Document content...",
            "project_id": 123,
            "document_type": "document"
        }
    }
    """
    
    if webhook_data.get('type') != 'INSERT' or webhook_data.get('table') != 'documents':
        return {'error': 'Not a document insertion webhook'}
    
    document = webhook_data.get('record', {})
    
    # Validate required fields
    required_fields = ['id', 'title', 'content', 'project_id']
    missing_fields = [field for field in required_fields if not document.get(field)]
    
    if missing_fields:
        return {'error': f'Missing required fields: {missing_fields}'}
    
    if len(document.get('content', '')) < 100:
        return {'error': 'Document content too short for processing'}
    
    # Process the document
    processor = DocumentProcessor()
    
    try:
        result = processor.process_document_complete({
            'id': document['id'],
            'title': document['title'],
            'content': document['content'],
            'project_id': document['project_id'],
            'document_type': document.get('document_type', 'document'),
            'metadata': document.get('metadata', {})
        })
        
        return {
            'success': True,
            'document_id': document['id'],
            'processing_result': result
        }
        
    except Exception as e:
        return {
            'success': False,
            'document_id': document['id'],
            'error': str(e)
        }

def test_document_processing():
    """Test the document processing pipeline."""
    
    # Test document
    test_document = {
        'id': 'test-doc-' + datetime.now().strftime('%Y%m%d-%H%M%S'),
        'title': 'Test Document for Processing',
        'content': '''This is a test document for the RAG vectorization pipeline.
        
        The document contains important information about a construction project.
        
        Action Items:
        - Complete the environmental impact assessment by December 15th
        - Review contractor proposals and select primary contractor
        - Schedule site inspection with local authorities
        
        Decisions Made:
        - Approved budget increase of $50,000 for additional safety measures
        - Selected steel frame construction over concrete
        
        Risks Identified:
        - Weather delays could push completion date to Q2 2025
        - Material costs increasing due to supply chain issues
        - Permit approval may take longer than expected
        
        Key Facts:
        - Project budget: $2.5 million
        - Expected completion: March 2025
        - Team size: 15 contractors + 3 supervisors
        ''',
        'project_id': 1,
        'document_type': 'document',
        'metadata': {
            'test': True,
            'created_by': 'automated_test'
        }
    }
    
    processor = DocumentProcessor()
    
    print("🚀 Testing Railway API Document Processing")
    print("=" * 50)
    
    # Health check
    print("1. Checking API health...")
    health = processor.health_check()
    print(f"   Health status: {health.get('status', 'unknown')}")
    
    if health.get('status') != 'healthy':
        print(f"   ❌ API not healthy: {health}")
        return
    
    # Process document
    print(f"\\n2. Processing test document: {test_document['id']}")
    try:
        result = processor.process_document_complete(test_document)
        
        if result.get('success'):
            print("   ✅ Document processing completed successfully!")
            print(f"   📄 Document ID: {result.get('document_id')}")
            print(f"   🧩 Chunks created: {result.get('chunks_created', 0)}")
            print(f"   🔮 Embeddings generated: {result.get('embeddings_generated', 0)}")
            print(f"   💡 Insights generated: {result.get('insights_generated', 0)}")
        else:
            print(f"   ❌ Processing failed: {result}")
            
    except Exception as e:
        print(f"   ❌ Processing error: {e}")
    
    print("\\n" + "=" * 50)
    print("Test completed!")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_document_processing()
    else:
        print("Railway Document Processor")
        print("Usage:")
        print("  python document_processor.py test    # Run test")
        print("")
        print("Or use as a webhook handler for Supabase triggers")
