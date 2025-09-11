"""
Webhook Handler for Supabase Database Triggers

This script can be deployed as a separate service to handle Supabase webhooks
and trigger document processing via the Railway API.
"""

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from typing import Dict, Any, Optional
import requests
import os
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Supabase Webhook Handler", version="1.0.0")

# Configuration
RAILWAY_API_URL = os.getenv('RAILWAY_VECTORIZATION_API_URL', 'https://rag-vectorization-api-production.up.railway.app')
WEBHOOK_SECRET = os.getenv('SUPABASE_WEBHOOK_SECRET', '')

class SupabaseWebhook(BaseModel):
    """Supabase webhook payload model."""
    type: str
    table: str
    record: Dict[str, Any]
    schema: str
    old_record: Optional[Dict[str, Any]] = None

@app.post("/webhook/supabase/documents")
async def handle_document_webhook(webhook: SupabaseWebhook, request: Request):
    """
    Handle Supabase webhook for document insertions.
    
    This endpoint receives webhooks when documents are inserted into Supabase
    and forwards them to the Railway API for processing.
    """
    
    try:
        # Verify webhook authenticity (if secret is configured)
        if WEBHOOK_SECRET:
            signature = request.headers.get('Authorization', '')
            if not signature or signature != f'Bearer {WEBHOOK_SECRET}':
                raise HTTPException(status_code=401, detail="Invalid webhook signature")
        
        # Validate webhook type
        if webhook.type != 'INSERT' or webhook.table != 'documents':
            return {'message': 'Not a document insertion webhook', 'skipped': True}
        
        document = webhook.record
        
        # Validate required fields
        required_fields = ['id', 'title', 'content', 'project_id']
        missing_fields = [field for field in required_fields if not document.get(field)]
        
        if missing_fields:
            logger.warning(f"Document {document.get('id')} missing fields: {missing_fields}")
            return {'error': f'Missing required fields: {missing_fields}', 'skipped': True}
        
        if len(document.get('content', '')) < 100:
            logger.info(f"Document {document.get('id')} content too short, skipping")
            return {'message': 'Document content too short for processing', 'skipped': True}
        
        logger.info(f"Processing webhook for document: {document['id']} - {document['title']}")
        
        # Forward to Railway API for complete processing
        railway_response = requests.post(
            f"{RAILWAY_API_URL}/api/process-document",
            json={
                'id': document['id'],
                'title': document['title'],
                'content': document['content'],
                'project_id': document['project_id'],
                'document_type': document.get('document_type', 'document'),
                'metadata': document.get('metadata', {})
            },
            headers={'Content-Type': 'application/json'},
            timeout=120  # Allow up to 2 minutes for processing
        )
        
        if railway_response.status_code == 200:
            result = railway_response.json()
            logger.info(f"Successfully processed document {document['id']}: {result}")
            
            return {
                'success': True,
                'document_id': document['id'],
                'railway_result': result,
                'processed_at': datetime.now().isoformat()
            }
        else:
            error_msg = f"Railway API error: {railway_response.status_code} - {railway_response.text}"
            logger.error(error_msg)
            raise HTTPException(status_code=500, detail=error_msg)
            
    except requests.RequestException as e:
        error_msg = f"Failed to connect to Railway API: {str(e)}"
        logger.error(error_msg)
        raise HTTPException(status_code=503, detail=error_msg)
    
    except Exception as e:
        error_msg = f"Webhook processing failed: {str(e)}"
        logger.error(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    
    # Test Railway API connectivity
    railway_healthy = False
    try:
        response = requests.get(f"{RAILWAY_API_URL}/health", timeout=10)
        railway_healthy = response.status_code == 200
    except Exception as e:
        logger.warning(f"Railway API health check failed: {e}")
    
    return {
        'status': 'healthy',
        'service': 'supabase-webhook-handler',
        'railway_api_url': RAILWAY_API_URL,
        'railway_api_healthy': railway_healthy,
        'webhook_secret_configured': bool(WEBHOOK_SECRET),
        'timestamp': datetime.now().isoformat()
    }

@app.post("/test/webhook")
async def test_webhook():
    """Test endpoint to simulate a Supabase webhook."""
    
    test_webhook = SupabaseWebhook(
        type="INSERT",
        table="documents", 
        schema="public",
        record={
            'id': f'test-webhook-{datetime.now().strftime("%Y%m%d-%H%M%S")}',
            'title': 'Test Webhook Document',
            'content': '''This is a test document triggered via webhook simulation.
            
            Action Items:
            - Test the webhook processing pipeline
            - Verify Railway API integration works correctly
            - Validate that insights are generated properly
            
            Decisions:
            - Use webhook-based architecture for real-time processing
            - Implement proper error handling and retry logic
            
            Risks:
            - Network connectivity issues between services
            - Processing timeouts for large documents
            ''',
            'project_id': 1,
            'document_type': 'document',
            'metadata': {'test': True, 'source': 'webhook_test'}
        }
    )
    
    # Process the test webhook
    from fastapi import Request
    from unittest.mock import Mock
    
    mock_request = Mock(spec=Request)
    mock_request.headers = {'Authorization': f'Bearer {WEBHOOK_SECRET}' if WEBHOOK_SECRET else ''}
    
    return await handle_document_webhook(test_webhook, mock_request)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8002)))
