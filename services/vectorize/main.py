"""
Vectorization API for RAG Agent PM - Railway Compatible

This module provides API endpoints for document vectorization,
optimized for Railway deployment.
"""

import os
import json
import logging
import asyncio
from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import UUID

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import asyncpg
from dotenv import load_dotenv

# Import database utilities
try:
    from shared.utils.db_utils import db_pool, initialize_database, health_check, ensure_basic_schema
except ImportError:
    # Fallback for Railway deployment
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    from shared.utils.db_utils import db_pool, initialize_database, health_check, ensure_basic_schema

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="RAG Agent PM Vectorization API",
    description="API for document vectorization and RAG operations",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class VectorizeRequest(BaseModel):
    """Request model for vectorization."""
    document_id: str
    document_type: Optional[str] = "document"
    force_revectorize: bool = False
    use_intelligent_chunking: bool = True
    chunk_size: Optional[int] = 1000
    chunk_overlap: Optional[int] = 200


class VectorizeResponse(BaseModel):
    """Response model for vectorization."""
    success: bool
    document_id: str
    chunks_created: int
    embeddings_generated: int
    processing_time_ms: float
    message: Optional[str] = None
    error: Optional[str] = None


class DocumentSearchRequest(BaseModel):
    """Request model for document search."""
    query: str
    project_id: Optional[int] = None
    document_type: Optional[str] = None
    limit: int = Field(default=10, le=100)
    use_semantic: bool = True


class ExtractInsightsRequest(BaseModel):
    """Request model for insight extraction."""
    document_id: str
    extract_action_items: bool = True
    extract_decisions: bool = True
    extract_risks: bool = True


class VectorizationService:
    """Service for handling document vectorization."""
    
    def __init__(self):
        self.initialized = False
    
    async def initialize(self):
        """Initialize the service with Railway compatibility."""
        if not self.initialized:
            try:
                await initialize_database()
                await ensure_basic_schema()
                self.initialized = True
                logger.info("Vectorization service initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize vectorization service: {e}")
                # For Railway, allow service to start even if DB is not ready
                logger.warning("Service starting without database connection - will retry on requests")
    
    async def vectorize_document(
        self,
        document_id: str,
        force_revectorize: bool = False,
        use_intelligent_chunking: bool = True
    ) -> Dict[str, Any]:
        """Vectorize a document (simplified for Railway)."""
        
        start_time = datetime.now()
        
        try:
            async with db_pool.acquire() as conn:
                # Check if document exists
                document = await conn.fetchrow(
                    """
                    SELECT id, title, content, document_type, project_id, metadata
                    FROM documents
                    WHERE id = $1::uuid
                    """,
                    document_id
                )
                
                if not document:
                    raise ValueError(f"Document {document_id} not found")
                
                # For Railway deployment, return simplified response
                # TODO: Implement full vectorization when embeddings are configured
                processing_time = (datetime.now() - start_time).total_seconds() * 1000
                
                return {
                    'success': True,
                    'document_id': document_id,
                    'chunks_created': 0,
                    'embeddings_generated': 0,
                    'processing_time_ms': processing_time,
                    'message': 'Document processed (vectorization pending full implementation)'
                }
                
        except Exception as e:
            processing_time = (datetime.now() - start_time).total_seconds() * 1000
            logger.error(f"Vectorization failed for {document_id}: {e}")
            return {
                'success': False,
                'document_id': document_id,
                'chunks_created': 0,
                'embeddings_generated': 0,
                'processing_time_ms': processing_time,
                'error': str(e)
            }


# Initialize service
vectorization_service = VectorizationService()


@app.on_event("startup")
async def startup_event():
    """Application startup - initialize services."""
    logger.info("Starting Vectorization API...")
    try:
        await vectorization_service.initialize()
        logger.info("Vectorization API started successfully")
    except Exception as e:
        logger.error(f"Startup error: {e}")
        # Don't fail startup for Railway
        logger.warning("API starting with degraded functionality")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    try:
        from shared.utils.db_utils import close_database
        await close_database()
        logger.info("Vectorization API shutdown")
    except:
        logger.info("Vectorization API shutdown (no cleanup needed)")


@app.post("/api/vectorize", response_model=VectorizeResponse)
async def vectorize_document(
    request: VectorizeRequest,
    background_tasks: BackgroundTasks
):
    """
    Vectorize a document.
    
    This endpoint is called by pm-rag-vectorize after ingesting a document.
    """
    try:
        result = await vectorization_service.vectorize_document(
            document_id=request.document_id,
            force_revectorize=request.force_revectorize,
            use_intelligent_chunking=request.use_intelligent_chunking
        )
        
        return VectorizeResponse(**result)
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Vectorization failed: {e}")
        return VectorizeResponse(
            success=False,
            document_id=request.document_id,
            chunks_created=0,
            embeddings_generated=0,
            processing_time_ms=0,
            error=str(e)
        )


@app.post("/api/extract-insights")
async def extract_insights(request: ExtractInsightsRequest):
    """Extract AI insights from a document (placeholder for Railway)."""
    
    try:
        # For Railway deployment, return placeholder response
        return {
            'success': True,
            'document_id': request.document_id,
            'insights': {
                'action_items': [] if request.extract_action_items else None,
                'decisions': [] if request.extract_decisions else None,
                'risks': [] if request.extract_risks else None
            },
            'message': 'Insight extraction pending full implementation'
        }
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Insight extraction failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/documents/pending")
async def get_pending_documents(limit: int = 10):
    """Get documents pending vectorization."""
    try:
        async with db_pool.acquire() as conn:
            results = await conn.fetch("""
                SELECT 
                    id::text,
                    title,
                    document_type,
                    processing_status,
                    created_at
                FROM documents
                WHERE processing_status IN ('pending', 'processing')
                ORDER BY created_at DESC
                LIMIT $1
            """, limit)
            
            return {
                'documents': [dict(row) for row in results],
                'count': len(results)
            }
    except Exception as e:
        logger.error(f"Error getting pending documents: {e}")
        return {'documents': [], 'count': 0, 'error': str(e)}


@app.post("/api/search")
async def search_documents(request: DocumentSearchRequest):
    """Search documents with simple keyword matching."""
    
    try:
        # For Railway deployment, use simple text search
        async with db_pool.acquire() as conn:
            conditions = []
            params = []
            param_count = 1
            
            if request.query:
                conditions.append(f"""
                    (title ILIKE ${param_count} OR 
                     content ILIKE ${param_count})
                """)
                params.append(f'%{request.query}%')
                param_count += 1
            
            if request.project_id:
                conditions.append(f"project_id = ${param_count}")
                params.append(request.project_id)
                param_count += 1
            
            if request.document_type:
                conditions.append(f"document_type = ${param_count}")
                params.append(request.document_type)
                param_count += 1
            
            where_clause = " AND ".join(conditions) if conditions else "1=1"
            
            rows = await conn.fetch(
                f"""
                SELECT 
                    id::text,
                    title,
                    source,
                    document_type,
                    project_id,
                    created_at
                FROM documents
                WHERE {where_clause}
                ORDER BY created_at DESC
                LIMIT ${param_count}
                """,
                *params,
                request.limit
            )
            
            return {
                'results': [dict(row) for row in rows],
                'count': len(rows)
            }
            
    except Exception as e:
        logger.error(f"Document search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check_endpoint():
    """Health check endpoint with database connectivity test."""
    try:
        db_health = await health_check()
        return {
            'status': 'healthy',
            'service': 'rag-agent-pm-vectorization',
            'timestamp': datetime.now().isoformat(),
            'database': db_health,
            'railway_environment': bool(os.getenv("RAILWAY_ENVIRONMENT")),
            'database_url_configured': bool(os.getenv("DATABASE_URL"))
        }
    except Exception as e:
        return {
            'status': 'degraded',
            'service': 'rag-agent-pm-vectorization',
            'timestamp': datetime.now().isoformat(),
            'database': {'status': 'unhealthy', 'error': str(e)},
            'railway_environment': bool(os.getenv("RAILWAY_ENVIRONMENT")),
            'database_url_configured': bool(os.getenv("DATABASE_URL"))
        }


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        'service': 'RAG Agent PM Vectorization API',
        'version': '1.0.0',
        'status': 'running',
        'endpoints': [
            '/health',
            '/api/vectorize',
            '/api/extract-insights',
            '/api/documents/pending',
            '/api/search'
        ]
    }


# For Railway deployment
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
