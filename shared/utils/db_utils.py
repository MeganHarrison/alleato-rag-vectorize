"""
Database utilities for PostgreSQL connection and operations.
Enhanced for Railway deployment with better error handling.
"""

import os
import json
import asyncio
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager
from uuid import UUID
import logging

import asyncpg
from asyncpg.pool import Pool
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


class DatabasePool:
    """Manages PostgreSQL connection pool with Railway compatibility."""
    
    def __init__(self, database_url: Optional[str] = None):
        """
        Initialize database pool.
        
        Args:
            database_url: PostgreSQL connection URL
        """
        self.database_url = database_url or os.getenv("DATABASE_URL")
        if not self.database_url:
            raise ValueError("DATABASE_URL environment variable not set")
        
        self.pool: Optional[Pool] = None
        self._connection_retries = 3
        self._retry_delay = 2
    
    async def initialize(self):
        """Create connection pool with retry logic for Railway."""
        if self.pool:
            return
            
        for attempt in range(self._connection_retries):
            try:
                logger.info(f"Attempting database connection (attempt {attempt + 1}/{self._connection_retries})")
                
                # For Railway, use more conservative connection settings
                self.pool = await asyncpg.create_pool(
                    self.database_url,
                    min_size=1,  # Reduced for Railway
                    max_size=5,  # Reduced for Railway
                    max_inactive_connection_lifetime=300,
                    command_timeout=30,  # Reduced timeout
                    server_settings={
                        'application_name': 'railway_rag_app',
                        'search_path': 'public'
                    }
                )
                
                # Test the connection
                async with self.pool.acquire() as conn:
                    await conn.fetchval("SELECT 1")
                
                logger.info("Database connection pool initialized successfully")
                return
                
            except Exception as e:
                logger.warning(f"Database connection attempt {attempt + 1} failed: {e}")
                
                if attempt < self._connection_retries - 1:
                    logger.info(f"Retrying in {self._retry_delay} seconds...")
                    await asyncio.sleep(self._retry_delay)
                else:
                    logger.error("All database connection attempts failed")
                    raise
    
    async def close(self):
        """Close connection pool."""
        if self.pool:
            await self.pool.close()
            self.pool = None
            logger.info("Database connection pool closed")
    
    @asynccontextmanager
    async def acquire(self):
        """Acquire a connection from the pool."""
        if not self.pool:
            await self.initialize()
        
        try:
            async with self.pool.acquire() as connection:
                yield connection
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            # Try to reinitialize the pool if connection failed
            if "connection" in str(e).lower():
                logger.info("Attempting to reinitialize database pool...")
                await self.close()
                await self.initialize()
                async with self.pool.acquire() as connection:
                    yield connection
            else:
                raise


# Global database pool instance
db_pool = DatabasePool()


async def initialize_database():
    """Initialize database connection pool with Railway compatibility."""
    try:
        await db_pool.initialize()
        logger.info("Database initialization completed")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        # For Railway, don't fail completely - let the service start
        # and try to reconnect later
        if "network" in str(e).lower() or "unreachable" in str(e).lower():
            logger.warning("Network connectivity issue - will retry connections as needed")
        else:
            raise


async def close_database():
    """Close database connection pool."""
    await db_pool.close()

# Document Management Functions
async def get_document(document_id: str) -> Optional[Dict[str, Any]]:
    """
    Get document by ID.
    
    Args:
        document_id: Document UUID
        
    Returns:
        Document data or None if not found
    """
    try:
        async with db_pool.acquire() as conn:
            result = await conn.fetchrow("""
                SELECT 
                    id::text,
                    title,
                    content,
                    document_type,
                    source,
                    project_id,
                    metadata,
                    processing_status,
                    created_at,
                    updated_at
                FROM documents
                WHERE id = $1::uuid
            """, document_id)
            
            return dict(result) if result else None
    except Exception as e:
        logger.error(f"Error getting document {document_id}: {e}")
        return None


async def create_document(
    title: str,
    content: str,
    document_type: str = "document",
    source: Optional[str] = None,
    project_id: Optional[int] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> str:
    """
    Create a new document.
    
    Returns:
        Document ID
    """
    try:
        async with db_pool.acquire() as conn:
            result = await conn.fetchval("""
                INSERT INTO documents (
                    title, content, document_type, source, project_id, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id::text
            """, title, content, document_type, source, project_id, 
            json.dumps(metadata) if metadata else None)
            
            return result
    except Exception as e:
        logger.error(f"Error creating document: {e}")
        raise


async def update_document_status(document_id: str, status: str):
    """Update document processing status."""
    try:
        async with db_pool.acquire() as conn:
            await conn.execute("""
                UPDATE documents 
                SET processing_status = $1, updated_at = NOW()
                WHERE id = $2::uuid
            """, status, document_id)
    except Exception as e:
        logger.error(f"Error updating document status: {e}")


async def get_chunks(document_id: str) -> List[Dict[str, Any]]:
    """Get all chunks for a document."""
    try:
        async with db_pool.acquire() as conn:
            results = await conn.fetch("""
                SELECT 
                    id::text,
                    chunk_index,
                    content,
                    metadata,
                    embedding,
                    created_at
                FROM chunks
                WHERE document_id = $1::uuid
                ORDER BY chunk_index
            """, document_id)
            
            return [dict(row) for row in results]
    except Exception as e:
        logger.error(f"Error getting chunks for document {document_id}: {e}")
        return []


async def create_chunk(
    document_id: str,
    chunk_index: int,
    content: str,
    embedding: Optional[List[float]] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> str:
    """Create a new chunk."""
    try:
        async with db_pool.acquire() as conn:
            result = await conn.fetchval("""
                INSERT INTO chunks (
                    document_id, chunk_index, content, embedding, metadata
                ) VALUES ($1::uuid, $2, $3, $4, $5)
                RETURNING id::text
            """, document_id, chunk_index, content, embedding, 
            json.dumps(metadata) if metadata else None)
            
            return result
    except Exception as e:
        logger.error(f"Error creating chunk: {e}")
        raise


async def delete_chunks(document_id: str):
    """Delete all chunks for a document."""
    try:
        async with db_pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM chunks WHERE document_id = $1::uuid",
                document_id
            )
    except Exception as e:
        logger.error(f"Error deleting chunks for document {document_id}: {e}")


async def search_documents(
    query: str,
    limit: int = 10,
    project_id: Optional[int] = None,
    document_type: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Simple text search for documents."""
    try:
        async with db_pool.acquire() as conn:
            conditions = ["(title ILIKE $1 OR content ILIKE $1)"]
            params = [f'%{query}%']
            param_count = 2
            
            if project_id:
                conditions.append(f"project_id = ${param_count}")
                params.append(project_id)
                param_count += 1
            
            if document_type:
                conditions.append(f"document_type = ${param_count}")
                params.append(document_type)
                param_count += 1
            
            where_clause = " AND ".join(conditions)
            
            results = await conn.fetch(f"""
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
            """, *params, limit)
            
            return [dict(row) for row in results]
    except Exception as e:
        logger.error(f"Error searching documents: {e}")
        return []


# Health check function
async def health_check() -> Dict[str, Any]:
    """Check database connectivity."""
    try:
        async with db_pool.acquire() as conn:
            result = await conn.fetchval("SELECT 1")
            return {
                "status": "healthy",
                "database": "connected",
                "timestamp": datetime.now().isoformat()
            }
    except Exception as e:
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }


# Simplified initialization for Railway
async def ensure_basic_schema():
    """Ensure basic schema exists - simplified for Railway."""
    try:
        async with db_pool.acquire() as conn:
            await conn.execute("""
                -- Enable required extensions
                CREATE EXTENSION IF NOT EXISTS vector;
                CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
                
                -- Basic documents table
                CREATE TABLE IF NOT EXISTS documents (
                    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                    title TEXT NOT NULL,
                    source TEXT,
                    content TEXT NOT NULL,
                    document_type TEXT DEFAULT 'document',
                    project_id INTEGER,
                    processing_status TEXT DEFAULT 'pending',
                    processing_error TEXT,
                    processed_at TIMESTAMP WITH TIME ZONE,
                    chunk_count INTEGER,
                    metadata JSONB DEFAULT '{}',
                    tags TEXT[],
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Basic chunks table
                CREATE TABLE IF NOT EXISTS chunks (
                    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    content TEXT NOT NULL,
                    embedding vector(1536),
                    chunk_index INTEGER NOT NULL,
                    chunk_type TEXT DEFAULT 'standard',
                    metadata JSONB DEFAULT '{}',
                    token_count INTEGER,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Basic indexes
                CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(processing_status);
                CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
            """)
            logger.info("Basic schema ensured")
    except Exception as e:
        logger.error(f"Failed to ensure basic schema: {e}")
