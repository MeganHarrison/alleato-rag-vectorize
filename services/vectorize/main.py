"""
Enhanced Vectorization API for RAG Agent PM with Supabase Integration

This module provides API endpoints for document vectorization and insights generation,
triggered automatically when documents are added to Supabase.
"""

import os
import json
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import UUID

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import asyncpg
from dotenv import load_dotenv
import openai

# Import our enhanced components
from shared.utils.db_utils import db_pool, initialize_database
from .intelligent_chunker import IntelligentChunker
from .embedder import create_embedder

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize OpenAI client
openai_client = openai.AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Create FastAPI app
app = FastAPI(
    title="RAG Agent PM Vectorization API",
    description="Enhanced API for document vectorization and AI insights generation",
    version="2.0.0"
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


class DocumentCreateRequest(BaseModel):
    """Request model for creating documents."""
    id: str
    title: str
    content: str
    project_id: int
    document_type: Optional[str] = "document"
    metadata: Optional[Dict[str, Any]] = None


class ExtractInsightsRequest(BaseModel):
    """Request model for insight extraction."""
    document_id: str
    project_id: int
    title: str
    content: str
    extract_action_items: bool = True
    extract_decisions: bool = True
    extract_risks: bool = True


class InsightsResponse(BaseModel):
    """Response model for insights extraction."""
    success: bool
    document_id: str
    insights_generated: int
    insights: List[Dict[str, Any]]
    processing_time_ms: float
    error: Optional[str] = None


class VectorizationService:
    """Enhanced service for handling document vectorization."""
    
    def __init__(self):
        self.chunker = None
        self.embedder = None
        self.initialized = False
    
    async def initialize(self):
        """Initialize the service."""
        if not self.initialized:
            await initialize_database()
            
            self.chunker = IntelligentChunker(
                base_chunk_size=1000,
                chunk_overlap=200,
                enable_hierarchical=True,
                enable_semantic=True
            )
            
            self.embedder = create_embedder()
            self.initialized = True
            
            logger.info("Vectorization service initialized")
    
    async def create_document(self, doc_data: DocumentCreateRequest) -> Dict[str, Any]:
        """Create a document in the database."""
        try:
            async with db_pool.acquire() as conn:
                # Insert document
                await conn.execute(
                    """
                    INSERT INTO documents (
                        id, title, content, project_id, document_type, 
                        metadata, processing_status, created_at
                    ) VALUES (
                        $1::uuid, $2, $3, $4, $5, $6, 'pending', NOW()
                    )
                    ON CONFLICT (id) DO UPDATE SET
                        title = EXCLUDED.title,
                        content = EXCLUDED.content,
                        project_id = EXCLUDED.project_id,
                        document_type = EXCLUDED.document_type,
                        metadata = EXCLUDED.metadata,
                        processing_status = 'pending',
                        updated_at = NOW()
                    """,
                    doc_data.id,
                    doc_data.title,
                    doc_data.content,
                    doc_data.project_id,
                    doc_data.document_type,
                    json.dumps(doc_data.metadata) if doc_data.metadata else None
                )
                
                return {
                    'success': True,
                    'document_id': doc_data.id,
                    'message': 'Document created successfully'
                }
                
        except Exception as e:
            logger.error(f"Failed to create document {doc_data.id}: {e}")
            raise e
    
    async def vectorize_document(
        self,
        document_id: str,
        force_revectorize: bool = False,
        use_intelligent_chunking: bool = True
    ) -> Dict[str, Any]:
        """Enhanced vectorization with better error handling."""
        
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
                
                if not document['content'] or len(document['content']) < 100:
                    raise ValueError(f"Document {document_id} has insufficient content for vectorization")
                
                # Check if already vectorized
                if not force_revectorize:
                    existing_chunks = await conn.fetchval(
                        "SELECT COUNT(*) FROM chunks WHERE document_id = $1::uuid",
                        document_id
                    )
                    
                    if existing_chunks > 0:
                        return {
                            'success': True,
                            'document_id': document_id,
                            'chunks_created': 0,
                            'embeddings_generated': 0,
                            'message': f'Document already vectorized with {existing_chunks} chunks'
                        }
                
                # Update status to processing
                await conn.execute(
                    """
                    UPDATE documents
                    SET processing_status = 'processing', updated_at = NOW()
                    WHERE id = $1::uuid
                    """,
                    document_id
                )
                
                # Delete existing chunks if revectorizing
                if force_revectorize:
                    await conn.execute(
                        "DELETE FROM chunks WHERE document_id = $1::uuid",
                        document_id
                    )
                
                # Chunk the document
                chunk_texts = await self.chunk_document(
                    document['content'], 
                    use_intelligent_chunking
                )
                
                if not chunk_texts:
                    raise ValueError("No chunks generated from document content")
                
                # Generate embeddings
                embeddings = await self.generate_embeddings(chunk_texts)
                
                # Store chunks and embeddings
                chunks_created = 0
                async with conn.transaction():
                    for i, (text, embedding) in enumerate(zip(chunk_texts, embeddings)):
                        # Convert embedding to PostgreSQL format
                        embedding_str = '[' + ','.join(map(str, embedding)) + ']'
                        
                        await conn.execute(
                            """
                            INSERT INTO chunks (
                                document_id,
                                content,
                                embedding,
                                chunk_index,
                                chunk_type,
                                metadata,
                                token_count
                            ) VALUES (
                                $1::uuid, $2, $3::vector, $4, $5, $6, $7
                            )
                            """,
                            document_id,
                            text,
                            embedding_str,
                            i,
                            'standard',
                            json.dumps({
                                'document_title': document['title'],
                                'project_id': document['project_id'],
                                'generation_timestamp': datetime.now().isoformat(),
                                'model': 'text-embedding-3-large'
                            }),
                            len(text.split())  # Simple token count
                        )
                        chunks_created += 1
                
                # Update document status
                await conn.execute(
                    """
                    UPDATE documents
                    SET 
                        processing_status = 'completed',
                        processed_at = NOW(),
                        updated_at = NOW(),
                        chunk_count = $2
                    WHERE id = $1::uuid
                    """,
                    document_id,
                    chunks_created
                )
                
                processing_time = (datetime.now() - start_time).total_seconds() * 1000
                
                return {
                    'success': True,
                    'document_id': document_id,
                    'chunks_created': chunks_created,
                    'embeddings_generated': len(embeddings),
                    'processing_time_ms': processing_time,
                    'message': f'Successfully vectorized document with {chunks_created} chunks'
                }
                
        except Exception as e:
            logger.error(f"Vectorization failed for document {document_id}: {e}")
            
            # Update document status to failed
            try:
                async with db_pool.acquire() as conn:
                    await conn.execute(
                        """
                        UPDATE documents
                        SET 
                            processing_status = 'failed',
                            processing_error = $2,
                            updated_at = NOW()
                        WHERE id = $1::uuid
                        """,
                        document_id,
                        str(e)
                    )
            except:
                pass
            
            raise e
    
    async def chunk_document(self, content: str, use_intelligent: bool = True) -> List[str]:
        """Chunk document content."""
        if use_intelligent and self.chunker:
            try:
                chunks, _ = await self.chunker.chunk_document(
                    content=content,
                    document_id="temp",
                    metadata={}
                )
                return [chunk.content for chunk in chunks]
            except Exception as e:
                logger.warning(f"Intelligent chunking failed, falling back to simple: {e}")
        
        # Fallback to simple chunking
        from langchain.text_splitter import RecursiveCharacterTextSplitter
        
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", " ", ""]
        )
        
        return splitter.split_text(content)
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for text chunks."""
        try:
            # Process in batches to avoid API limits
            batch_size = 50
            all_embeddings = []
            
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                
                response = await openai_client.embeddings.create(
                    model="text-embedding-3-large",
                    input=batch
                )
                
                batch_embeddings = [item.embedding for item in response.data]
                all_embeddings.extend(batch_embeddings)
            
            return all_embeddings
            
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            raise e
    
    async def extract_insights(
        self,
        document_id: str,
        project_id: int,
        title: str,
        content: str,
        extract_action_items: bool = True,
        extract_decisions: bool = True,
        extract_risks: bool = True
    ) -> Dict[str, Any]:
        """Extract AI insights from document content."""
        
        start_time = datetime.now()
        
        try:
            # Get project context
            async with db_pool.acquire() as conn:
                project = await conn.fetchrow(
                    "SELECT name, description FROM projects WHERE id = $1",
                    project_id
                )
                
                project_name = project['name'] if project else 'Unknown Project'
                project_description = project['description'] if project else ''
                
                # Check for existing insights to prevent duplicates
                existing_insights = await conn.fetch(
                    """
                    SELECT title, insight_type 
                    FROM ai_insights 
                    WHERE document_id = $1::uuid
                    """,
                    document_id
                )
                
                existing_keys = {
                    f"{insight['title'].lower()}:{insight['insight_type']}"
                    for insight in existing_insights
                }
            
            # Extract insights using AI
            insights = await self.extract_insights_with_ai(
                content=content[:5000],  # Limit content length
                title=title,
                project_name=project_name,
                project_description=project_description
            )
            
            # Filter out duplicates
            new_insights = []
            for insight in insights:
                key = f"{insight['title'].lower()}:{insight['type']}"
                if key not in existing_keys:
                    new_insights.append(insight)
            
            # Store insights in database
            insights_stored = 0
            if new_insights:
                async with db_pool.acquire() as conn:
                    for insight in new_insights:
                        try:
                            await conn.execute(
                                """
                                INSERT INTO ai_insights (
                                    document_id, project_id, insight_type,
                                    title, description, confidence_score,
                                    severity, assigned_to, due_date,
                                    status, metadata, created_at
                                ) VALUES (
                                    $1::uuid, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, NOW()
                                )
                                """,
                                document_id,
                                project_id,
                                insight['type'],
                                insight['title'][:200],  # Ensure fits in DB
                                insight['description'],
                                insight.get('confidence', 0.8),
                                insight.get('severity', 'medium'),
                                insight.get('assigned_to'),
                                insight.get('due_date'),
                                'open',
                                json.dumps({
                                    'source_document_title': title,
                                    'generation_timestamp': datetime.now().isoformat(),
                                    'model': 'gpt-4'
                                })
                            )
                            insights_stored += 1
                        except Exception as e:
                            logger.error(f"Failed to store insight: {e}")
                            continue
            
            processing_time = (datetime.now() - start_time).total_seconds() * 1000
            
            return {
                'success': True,
                'document_id': document_id,
                'insights_generated': insights_stored,
                'insights': new_insights,
                'processing_time_ms': processing_time
            }
            
        except Exception as e:
            logger.error(f"Insight extraction failed for document {document_id}: {e}")
            raise e
    
    async def extract_insights_with_ai(
        self,
        content: str,
        title: str,
        project_name: str,
        project_description: str
    ) -> List[Dict[str, Any]]:
        """Use AI to extract insights from content."""
        
        prompt = f"""You are an expert project manager analyzing a document for actionable insights.

Document Title: "{title}"
Project: "{project_name}"
Project Description: "{project_description}"

Content:
{content}

Extract specific, actionable insights from this document. Focus on:
1. ACTION ITEMS - Specific tasks that need to be completed
2. DECISIONS - Important decisions that were made or need to be made  
3. RISKS - Potential issues, blockers, or concerns identified
4. FACTS - Important factual information relevant to the project

For each insight, provide:
- type: One of "action_item", "decision", "risk", "fact"
- title: Clear, concise title (max 100 chars)
- description: Detailed description with context
- confidence: Score from 0.0 to 1.0 indicating confidence
- severity: "low", "medium", "high", or "critical" (for risks and action items)
- assigned_to: Person responsible (if mentioned)
- due_date: Due date in YYYY-MM-DD format (if mentioned)

Return ONLY a JSON array of insights. Be specific and actionable.

Example:
[
  {{
    "type": "action_item",
    "title": "Complete environmental assessment",
    "description": "The environmental impact assessment needs completion before permits can be approved.",
    "confidence": 0.9,
    "severity": "high",
    "assigned_to": "Environmental Team",
    "due_date": "2025-10-15"
  }}
]"""

        try:
            response = await openai_client.chat.completions.create(
                model='gpt-4o',
                messages=[
                    {
                        'role': 'system',
                        'content': 'You are an expert project manager. Extract specific, actionable insights from documents. Return only valid JSON.'
                    },
                    {
                        'role': 'user', 
                        'content': prompt
                    }
                ],
                temperature=0.3,
                max_tokens=2000,
            )

            response_text = response.choices[0].message.content.strip()
            
            # Clean response (remove potential markdown code blocks)
            response_text = response_text.replace('```json\n', '').replace('```\n', '').replace('```', '').strip()

            insights = json.loads(response_text)
            
            if not isinstance(insights, list):
                raise ValueError('Response is not an array')

            # Validate and clean insights
            valid_insights = []
            for insight in insights:
                if (insight.get('type') and 
                    insight.get('title') and 
                    insight.get('description') and
                    insight['type'] in ['action_item', 'decision', 'risk', 'fact']):
                    
                    # Clean and validate insight
                    cleaned_insight = {
                        'type': insight['type'],
                        'title': insight['title'][:100],  # Truncate title
                        'description': insight['description'],
                        'confidence': max(0, min(1, insight.get('confidence', 0.5))),
                        'severity': insight.get('severity', 'medium')
                    }
                    
                    # Add optional fields if present
                    if insight.get('assigned_to'):
                        cleaned_insight['assigned_to'] = insight['assigned_to']
                    if insight.get('due_date'):
                        cleaned_insight['due_date'] = insight['due_date']
                    
                    # Validate severity
                    if cleaned_insight['severity'] not in ['low', 'medium', 'high', 'critical']:
                        cleaned_insight['severity'] = 'medium'
                    
                    valid_insights.append(cleaned_insight)

            return valid_insights

        except Exception as e:
            logger.error(f"AI insight extraction failed: {e}")
            return []


# Create service instance
vectorization_service = VectorizationService()


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    try:
        database_url = os.getenv("DATABASE_URL")
        if not database_url:
            logger.error("DATABASE_URL environment variable not set!")
            raise ValueError("DATABASE_URL not configured")
        
        logger.info("Initializing vectorization service...")
        await vectorization_service.initialize()
        logger.info("Enhanced Vectorization API started successfully")
        
    except Exception as e:
        logger.error(f"Failed to start application: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    if db_pool:
        await db_pool.close()
    logger.info("Vectorization API shutdown")


@app.post("/api/documents", response_model=Dict[str, Any])
async def create_document(request: DocumentCreateRequest):
    """Create a document in the database."""
    try:
        result = await vectorization_service.create_document(request)
        return result
    except Exception as e:
        logger.error(f"Document creation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/vectorize", response_model=VectorizeResponse)
async def vectorize_document(request: VectorizeRequest):
    """
    Vectorize a document.
    
    This endpoint creates embeddings and stores them for semantic search.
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


@app.post("/api/extract-insights", response_model=InsightsResponse)
async def extract_insights(request: ExtractInsightsRequest):
    """Extract AI insights from a document."""
    
    try:
        result = await vectorization_service.extract_insights(
            document_id=request.document_id,
            project_id=request.project_id,
            title=request.title,
            content=request.content,
            extract_action_items=request.extract_action_items,
            extract_decisions=request.extract_decisions,
            extract_risks=request.extract_risks
        )
        
        return InsightsResponse(**result)
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Insight extraction failed: {e}")
        return InsightsResponse(
            success=False,
            document_id=request.document_id,
            insights_generated=0,
            insights=[],
            processing_time_ms=0,
            error=str(e)
        )


@app.post("/api/process-document")
async def process_document_complete(request: DocumentCreateRequest):
    """
    Complete document processing: create, vectorize, and extract insights.
    
    This is the main endpoint for triggering the full pipeline.
    """
    try:
        # Create document
        create_result = await vectorization_service.create_document(request)
        
        if not create_result['success']:
            raise Exception("Document creation failed")
        
        # Vectorize document
        vector_result = await vectorization_service.vectorize_document(
            document_id=request.id,
            use_intelligent_chunking=True
        )
        
        # Extract insights
        insights_result = await vectorization_service.extract_insights(
            document_id=request.id,
            project_id=request.project_id,
            title=request.title,
            content=request.content
        )
        
        return {
            'success': True,
            'document_id': request.id,
            'document_created': create_result['success'],
            'chunks_created': vector_result.get('chunks_created', 0),
            'embeddings_generated': vector_result.get('embeddings_generated', 0),
            'insights_generated': insights_result.get('insights_generated', 0),
            'message': 'Document processed successfully with vectorization and insights'
        }
        
    except Exception as e:
        logger.error(f"Complete document processing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/documents/pending")
async def get_pending_documents(limit: int = 10):
    """Get documents pending vectorization."""
    
    try:
        async with db_pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT 
                    id::text,
                    title,
                    document_type,
                    project_id,
                    created_at,
                    processing_status
                FROM documents
                WHERE processing_status = 'pending'
                   OR processing_status = 'failed'
                ORDER BY created_at ASC
                LIMIT $1
                """,
                limit
            )
            
            return {
                'documents': [dict(row) for row in rows],
                'count': len(rows)
            }
            
    except Exception as e:
        logger.error(f"Failed to get pending documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/documents/recent")
async def get_recent_documents(limit: int = 5, document_type: Optional[str] = None):
    """Get recent documents."""
    
    try:
        async with db_pool.acquire() as conn:
            if document_type:
                rows = await conn.fetch(
                    """
                    SELECT 
                        id::text,
                        title,
                        document_type,
                        project_id,
                        created_at,
                        processing_status
                    FROM documents
                    WHERE document_type = $1
                    ORDER BY created_at DESC
                    LIMIT $2
                    """,
                    document_type,
                    limit
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT 
                        id::text,
                        title,
                        document_type,
                        project_id,
                        created_at,
                        processing_status
                    FROM documents
                    ORDER BY created_at DESC
                    LIMIT $1
                    """,
                    limit
                )
            
            return {
                'documents': [dict(row) for row in rows],
                'count': len(rows)
            }
            
    except Exception as e:
        logger.error(f"Failed to get recent documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/search")
async def search_documents(
    query: str,
    limit: int = 10,
    search_type: str = "semantic",
    project_id: Optional[int] = None,
    document_type: Optional[str] = None
):
    """Search documents with semantic or keyword search."""
    
    try:
        if search_type == "semantic":
            # Generate embedding for query
            embedding_response = await openai_client.embeddings.create(
                model="text-embedding-3-large",
                input=query
            )
            query_embedding = embedding_response.data[0].embedding
            embedding_str = '[' + ','.join(map(str, query_embedding)) + ']'
            
            # Semantic search using vector similarity
            async with db_pool.acquire() as conn:
                # Base query with optional filters
                where_conditions = []
                params = [embedding_str, limit]
                param_count = 3
                
                if project_id:
                    where_conditions.append(f"d.project_id = ${param_count}")
                    params.append(project_id)
                    param_count += 1
                
                if document_type:
                    where_conditions.append(f"d.document_type = ${param_count}")
                    params.append(document_type)
                    param_count += 1
                
                where_clause = ""
                if where_conditions:
                    where_clause = "AND " + " AND ".join(where_conditions)
                
                rows = await conn.fetch(
                    f"""
                    SELECT 
                        c.content,
                        c.embedding <=> $1::vector as similarity,
                        c.metadata,
                        d.title as document_title,
                        d.id::text as document_id,
                        d.source as document_source
                    FROM chunks c
                    JOIN documents d ON d.id = c.document_id
                    WHERE 1=1 {where_clause}
                    ORDER BY c.embedding <=> $1::vector
                    LIMIT $2
                    """,
                    *params
                )
                
                results = [
                    {
                        'content': row['content'],
                        'similarity': float(1 - row['similarity']),  # Convert distance to similarity
                        'metadata': json.loads(row['metadata']) if row['metadata'] else {},
                        'document_title': row['document_title'],
                        'document_id': row['document_id'],
                        'document_source': row['document_source'] or 'Railway API'
                    }
                    for row in rows
                ]
                
                return {
                    'results': results,
                    'count': len(results),
                    'search_type': 'semantic'
                }
        
        else:
            # Keyword search
            async with db_pool.acquire() as conn:
                conditions = ["(d.title ILIKE $1 OR d.content ILIKE $1)"]
                params = [f'%{query}%']
                param_count = 2
                
                if project_id:
                    conditions.append(f"d.project_id = ${param_count}")
                    params.append(project_id)
                    param_count += 1
                
                if document_type:
                    conditions.append(f"d.document_type = ${param_count}")
                    params.append(document_type)
                    param_count += 1
                
                where_clause = " AND ".join(conditions)
                
                rows = await conn.fetch(
                    f"""
                    SELECT 
                        d.id::text,
                        d.title,
                        d.source,
                        d.document_type,
                        d.project_id,
                        d.created_at
                    FROM documents d
                    WHERE {where_clause}
                    ORDER BY d.created_at DESC
                    LIMIT ${param_count}
                    """,
                    *params,
                    limit
                )
                
                return {
                    'results': [dict(row) for row in rows],
                    'count': len(rows),
                    'search_type': 'keyword'
                }
                
    except Exception as e:
        logger.error(f"Document search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Enhanced health check endpoint."""
    
    database_url = os.getenv("DATABASE_URL")
    openai_key = os.getenv("OPENAI_API_KEY")
    
    # Test database connection
    db_healthy = False
    if database_url and vectorization_service.initialized:
        try:
            async with db_pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
                db_healthy = True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
    
    return {
        'status': 'healthy',
        'service': 'rag-agent-pm-vectorization-enhanced',
        'version': '2.0.0',
        'timestamp': datetime.now().isoformat(),
        'checks': {
            'database_configured': bool(database_url),
            'database_connected': db_healthy,
            'openai_configured': bool(openai_key),
            'service_initialized': vectorization_service.initialized,
        },
        'railway_deployment': bool(os.getenv("RAILWAY_ENVIRONMENT")),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8001)))
