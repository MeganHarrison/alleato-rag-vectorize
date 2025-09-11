"""
Enhanced Database Utilities with Supabase Integration

This module provides database connection management and schema initialization
for the RAG vectorization system.
"""

import os
import asyncio
import asyncpg
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Global database pool
db_pool: Optional[asyncpg.Pool] = None

async def initialize_database():
    """Initialize database connection pool and schema."""
    global db_pool
    
    if db_pool is not None:
        return db_pool
    
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL environment variable not set")
    
    try:
        # Create connection pool
        db_pool = await asyncpg.create_pool(
            database_url,
            min_size=2,
            max_size=10,
            command_timeout=60
        )
        
        logger.info("Database connection pool created successfully")
        
        # Initialize schema
        await ensure_schema_exists()
        
        return db_pool
        
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise e

async def ensure_schema_exists():
    """Ensure required database schema exists."""
    if not db_pool:
        raise RuntimeError("Database pool not initialized")
    
    try:
        async with db_pool.acquire() as conn:
            # Check if tables exist and create if needed
            await conn.execute("""
                -- Enable required extensions
                CREATE EXTENSION IF NOT EXISTS vector;
                CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
                
                -- Projects table (if not exists)
                CREATE TABLE IF NOT EXISTS projects (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT,
                    client_id INTEGER,
                    budget NUMERIC,
                    budget_used NUMERIC,
                    category TEXT,
                    aliases TEXT[],
                    keywords TEXT[],
                    team_members TEXT[],
                    stakeholders TEXT[],
                    address TEXT,
                    state TEXT,
                    phase TEXT,
                    current_phase TEXT,
                    completion_percentage INTEGER,
                    "start date" DATE,
                    "est completion" DATE,
                    "est revenue" NUMERIC,
                    "est profit" NUMERIC,
                    "job number" TEXT,
                    onedrive TEXT,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Documents table
                CREATE TABLE IF NOT EXISTS documents (
                    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                    title TEXT NOT NULL,
                    source TEXT,
                    content TEXT NOT NULL,
                    document_type TEXT DEFAULT 'document' CHECK (document_type IN ('meeting', 'document', 'manual', 'email', 'chat')),
                    project_id INTEGER REFERENCES projects(id),
                    
                    -- Meeting-specific fields
                    meeting_date DATE,
                    participants TEXT[],
                    duration_minutes INTEGER,
                    meeting_platform TEXT,
                    meeting_id TEXT,
                    
                    -- Processing status
                    processing_status TEXT DEFAULT 'pending' CHECK (processing_status IN ('pending', 'processing', 'completed', 'failed')),
                    processing_error TEXT,
                    processed_at TIMESTAMP WITH TIME ZONE,
                    chunk_count INTEGER,
                    
                    -- Metadata and timestamps
                    metadata JSONB DEFAULT '{}',
                    tags TEXT[],
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Chunks table for vectorized content
                CREATE TABLE IF NOT EXISTS chunks (
                    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    content TEXT NOT NULL,
                    embedding vector(1536),  -- OpenAI embedding dimension
                    chunk_index INTEGER NOT NULL,
                    chunk_type TEXT DEFAULT 'standard',
                    metadata JSONB DEFAULT '{}',
                    token_count INTEGER,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                
                -- AI Insights table
                CREATE TABLE IF NOT EXISTS ai_insights (
                    id SERIAL PRIMARY KEY,
                    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
                    project_id INTEGER REFERENCES projects(id),
                    insight_type TEXT CHECK (insight_type IN ('action_item', 'decision', 'risk', 'milestone', 'fact')),
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    confidence_score FLOAT DEFAULT 0.5,
                    severity TEXT CHECK (severity IN ('low', 'medium', 'high', 'critical')),
                    assigned_to TEXT,
                    due_date DATE,
                    status TEXT DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'completed', 'cancelled')),
                    metadata JSONB DEFAULT '{}',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    resolved_at TIMESTAMP WITH TIME ZONE
                );
                
                -- Processing queue table for background jobs
                CREATE TABLE IF NOT EXISTS processing_queue (
                    id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
                    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    project_id INTEGER NOT NULL REFERENCES projects(id),
                    task_type VARCHAR(50) NOT NULL CHECK (task_type IN ('vectorization', 'insights_generation')),
                    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
                    attempts INTEGER DEFAULT 0,
                    error_message TEXT,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                    processed_at TIMESTAMP WITH TIME ZONE,
                    CONSTRAINT unique_document_task UNIQUE (document_id, task_type)
                );
            """)
            
            # Create indexes for performance
            await conn.execute("""
                -- Indexes for documents table
                CREATE INDEX IF NOT EXISTS idx_documents_project_id ON documents(project_id);
                CREATE INDEX IF NOT EXISTS idx_documents_type ON documents(document_type);
                CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(processing_status);
                CREATE INDEX IF NOT EXISTS idx_documents_created_at ON documents(created_at DESC);
                
                -- Indexes for chunks table  
                CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
                CREATE INDEX IF NOT EXISTS idx_chunks_chunk_index ON chunks(document_id, chunk_index);
                
                -- Vector index for semantic search (this may take time on large datasets)
                CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
                
                -- Indexes for ai_insights table
                CREATE INDEX IF NOT EXISTS idx_ai_insights_document_id ON ai_insights(document_id);
                CREATE INDEX IF NOT EXISTS idx_ai_insights_project_id ON ai_insights(project_id);
                CREATE INDEX IF NOT EXISTS idx_ai_insights_type ON ai_insights(insight_type);
                CREATE INDEX IF NOT EXISTS idx_ai_insights_status ON ai_insights(status);
                
                -- Indexes for processing_queue table
                CREATE INDEX IF NOT EXISTS idx_processing_queue_status ON processing_queue(status, task_type, created_at);
                CREATE INDEX IF NOT EXISTS idx_processing_queue_document ON processing_queue(document_id);
            """)
            
            # Create database functions for queue processing
            await conn.execute("""
                -- Function to get next queued item for processing
                CREATE OR REPLACE FUNCTION get_next_queued_item(task_type_param TEXT)
                RETURNS TABLE (
                    queue_id UUID,
                    document_id UUID,
                    project_id INTEGER,
                    document_title TEXT,
                    document_content TEXT
                ) AS $$
                BEGIN
                    RETURN QUERY
                    UPDATE processing_queue pq
                    SET 
                        status = 'processing',
                        attempts = attempts + 1,
                        processed_at = NOW()
                    FROM documents d
                    WHERE pq.document_id = d.id
                        AND pq.task_type = task_type_param
                        AND pq.status IN ('pending', 'failed')
                        AND pq.attempts < 3
                        AND pq.id = (
                            SELECT id 
                            FROM processing_queue
                            WHERE task_type = task_type_param
                                AND status IN ('pending', 'failed')
                                AND attempts < 3
                            ORDER BY created_at
                            LIMIT 1
                            FOR UPDATE SKIP LOCKED
                        )
                    RETURNING pq.id, pq.document_id, pq.project_id, d.title, d.content;
                END;
                $$ LANGUAGE plpgsql;
                
                -- Function to mark processing as completed
                CREATE OR REPLACE FUNCTION mark_processing_completed(
                    queue_id_param UUID,
                    chunks_created INTEGER DEFAULT NULL,
                    insights_created INTEGER DEFAULT NULL
                )
                RETURNS VOID AS $$
                BEGIN
                    UPDATE processing_queue
                    SET 
                        status = 'completed',
                        processed_at = NOW(),
                        error_message = NULL
                    WHERE id = queue_id_param;
                    
                    -- Update document status
                    UPDATE documents
                    SET 
                        processing_status = 'completed',
                        processed_at = NOW()
                    WHERE id = (
                        SELECT document_id 
                        FROM processing_queue 
                        WHERE id = queue_id_param
                    );
                END;
                $$ LANGUAGE plpgsql;
                
                -- Function to mark processing as failed
                CREATE OR REPLACE FUNCTION mark_processing_failed(
                    queue_id_param UUID,
                    error_msg TEXT
                )
                RETURNS VOID AS $$
                BEGIN
                    UPDATE processing_queue
                    SET 
                        status = 'failed',
                        processed_at = NOW(),
                        error_message = error_msg
                    WHERE id = queue_id_param;
                    
                    UPDATE documents
                    SET 
                        processing_status = 'failed',
                        processing_error = error_msg
                    WHERE id = (
                        SELECT document_id 
                        FROM processing_queue 
                        WHERE id = queue_id_param
                    );
                END;
                $$ LANGUAGE plpgsql;
                
                -- Function for semantic search
                CREATE OR REPLACE FUNCTION match_chunks(
                    query_embedding vector(1536),
                    match_threshold float DEFAULT 0.5,
                    match_count int DEFAULT 10
                )
                RETURNS TABLE (
                    chunk_id UUID,
                    document_id UUID,
                    content TEXT,
                    similarity FLOAT,
                    metadata JSONB,
                    document_title TEXT,
                    document_source TEXT
                )
                LANGUAGE SQL STABLE
                AS $$
                    SELECT
                        c.id as chunk_id,
                        c.document_id,
                        c.content,
                        1 - (c.embedding <=> query_embedding) as similarity,
                        c.metadata,
                        d.title as document_title,
                        d.source as document_source
                    FROM chunks c
                    JOIN documents d ON d.id = c.document_id
                    WHERE 1 - (c.embedding <=> query_embedding) > match_threshold
                    ORDER BY c.embedding <=> query_embedding
                    LIMIT match_count;
                $$;
            """)
            
            # Create triggers for automatic processing
            await conn.execute("""
                -- Function to queue documents for processing
                CREATE OR REPLACE FUNCTION queue_document_processing()
                RETURNS TRIGGER AS $$
                BEGIN
                    -- Only process documents with substantial content and project_id
                    IF NEW.content IS NOT NULL 
                       AND LENGTH(NEW.content) > 100 
                       AND NEW.project_id IS NOT NULL THEN
                        
                        -- Queue for vectorization
                        INSERT INTO processing_queue (document_id, project_id, task_type)
                        VALUES (NEW.id, NEW.project_id, 'vectorization')
                        ON CONFLICT (document_id, task_type) DO NOTHING;
                        
                        -- Queue for insights generation
                        INSERT INTO processing_queue (document_id, project_id, task_type)
                        VALUES (NEW.id, NEW.project_id, 'insights_generation')
                        ON CONFLICT (document_id, task_type) DO NOTHING;
                        
                        -- Send notification via pg_notify for real-time processing
                        PERFORM pg_notify(
                            'document_processing',
                            json_build_object(
                                'document_id', NEW.id,
                                'project_id', NEW.project_id,
                                'title', NEW.title,
                                'document_type', NEW.document_type
                            )::text
                        );
                    END IF;
                    
                    RETURN NEW;
                END;
                $$ LANGUAGE plpgsql;
                
                -- Create trigger on documents table
                DROP TRIGGER IF EXISTS trigger_document_processing ON documents;
                CREATE TRIGGER trigger_document_processing
                    AFTER INSERT ON documents
                    FOR EACH ROW
                    EXECUTE FUNCTION queue_document_processing();
            """)
            
            logger.info("Database schema initialized successfully")
            
    except Exception as e:
        logger.error(f"Failed to ensure schema exists: {e}")
        raise e

async def close_db_pool():
    """Close the database connection pool."""
    global db_pool
    if db_pool:
        await db_pool.close()
        db_pool = None
        logger.info("Database connection pool closed")

def get_db_pool():
    """Get the current database pool."""
    return db_pool
