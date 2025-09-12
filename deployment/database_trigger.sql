-- Enhanced Supabase Database Triggers for Automatic Document Processing
-- Execute these commands in your Supabase SQL editor

-- Ensure required extensions are available
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 1. Enhanced documents table (update existing or create new)
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title TEXT NOT NULL,
    source TEXT,
    content TEXT NOT NULL,
    document_type TEXT DEFAULT 'document' CHECK (document_type IN ('meeting', 'document', 'manual', 'email', 'chat')),
    project_id INTEGER, -- References projects(id) but no FK to allow flexibility
    
    -- Meeting-specific fields (null for non-meeting documents)
    meeting_date DATE,
    participants TEXT[],
    duration_minutes INTEGER,
    meeting_platform TEXT,
    meeting_id TEXT,
    
    -- Processing status fields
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

-- 2. Enhanced chunks table for vectorized content
CREATE TABLE IF NOT EXISTS chunks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    embedding vector(1536), -- OpenAI text-embedding-3-large dimension
    chunk_index INTEGER NOT NULL,
    chunk_type TEXT DEFAULT 'standard',
    metadata JSONB DEFAULT '{}',
    token_count INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. Enhanced AI insights table
CREATE TABLE IF NOT EXISTS ai_insights (
    id SERIAL PRIMARY KEY,
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    project_id INTEGER, -- References projects(id) but flexible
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

-- 4. Processing queue table for Railway API integration
CREATE TABLE IF NOT EXISTS processing_queue (
    id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    project_id INTEGER,
    task_type VARCHAR(50) NOT NULL CHECK (task_type IN ('vectorization', 'insights_generation', 'railway_processing')),
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
    attempts INTEGER DEFAULT 0,
    error_message TEXT,
    railway_webhook_sent BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    processed_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT unique_document_task UNIQUE (document_id, task_type)
);

-- 5. Function to trigger Railway API processing
CREATE OR REPLACE FUNCTION notify_railway_api()
RETURNS TRIGGER AS $$
DECLARE
    webhook_url TEXT;
    payload JSON;
    http_request_id BIGINT;
BEGIN
    -- Only trigger for documents with substantial content and project_id
    IF NEW.content IS NOT NULL 
       AND LENGTH(NEW.content) > 100 
       AND NEW.project_id IS NOT NULL THEN
        
        -- Add to local processing queue
        INSERT INTO processing_queue (document_id, project_id, task_type)
        VALUES (NEW.id, NEW.project_id, 'railway_processing')
        ON CONFLICT (document_id, task_type) DO NOTHING;
        
        -- Prepare webhook payload for Railway API
        payload := json_build_object(
            'type', 'INSERT',
            'table', 'documents',
            'record', json_build_object(
                'id', NEW.id,
                'title', NEW.title,
                'content', NEW.content,
                'project_id', NEW.project_id,
                'document_type', NEW.document_type,
                'metadata', NEW.metadata,
                'created_at', NEW.created_at
            )
        );
        
        -- Send notification via pg_notify (for real-time listeners)
        PERFORM pg_notify(
            'railway_document_processing',
            payload::text
        );
        
        -- Also send via HTTP POST if http extension is available and webhook URL is set
        -- This requires the http extension: CREATE EXTENSION IF NOT EXISTS http;
        -- webhook_url := 'https://your-webhook-handler.com/process-document';
        
        -- Uncomment the following if you have the http extension and webhook URL:
        /*
        BEGIN
            SELECT http_post(
                webhook_url,
                payload::text,
                'application/json'
            ) INTO http_request_id;
            
            -- Update queue to mark webhook as sent
            UPDATE processing_queue 
            SET railway_webhook_sent = TRUE 
            WHERE document_id = NEW.id AND task_type = 'railway_processing';
            
        EXCEPTION WHEN OTHERS THEN
            -- Log the error but don't fail the trigger
            RAISE NOTICE 'HTTP webhook failed: %', SQLERRM;
        END;
        */
        
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 6. Create trigger on documents table
DROP TRIGGER IF EXISTS trigger_railway_processing ON documents;
CREATE TRIGGER trigger_railway_processing
    AFTER INSERT ON documents
    FOR EACH ROW
    EXECUTE FUNCTION notify_railway_api();

-- 7. Function to get next queued item for processing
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

-- 8. Function to mark processing as completed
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
        processed_at = NOW(),
        chunk_count = COALESCE(chunks_created, chunk_count)
    WHERE id = (
        SELECT document_id 
        FROM processing_queue 
        WHERE id = queue_id_param
    );
END;
$$ LANGUAGE plpgsql;

-- 9. Function to mark processing as failed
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

-- 10. Enhanced semantic search function
CREATE OR REPLACE FUNCTION match_chunks(
    query_embedding vector(1536),
    match_threshold float DEFAULT 0.5,
    match_count int DEFAULT 10,
    project_filter int DEFAULT NULL
)
RETURNS TABLE (
    chunk_id UUID,
    document_id UUID,
    content TEXT,
    similarity FLOAT,
    metadata JSONB,
    document_title TEXT,
    document_source TEXT,
    project_id INTEGER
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
        d.source as document_source,
        d.project_id
    FROM chunks c
    JOIN documents d ON d.id = c.document_id
    WHERE 1 - (c.embedding <=> query_embedding) > match_threshold
        AND (project_filter IS NULL OR d.project_id = project_filter)
    ORDER BY c.embedding <=> query_embedding
    LIMIT match_count;
$$;

-- 11. Function to get processing queue statistics
CREATE OR REPLACE FUNCTION get_queue_stats(task_type_filter TEXT DEFAULT NULL)
RETURNS TABLE (
    task_type TEXT,
    status TEXT,
    count BIGINT,
    avg_attempts NUMERIC,
    oldest_pending TIMESTAMP WITH TIME ZONE
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        pq.task_type::TEXT,
        pq.status::TEXT,
        COUNT(*)::BIGINT,
        AVG(pq.attempts)::NUMERIC,
        MIN(pq.created_at) as oldest_pending
    FROM processing_queue pq
    WHERE (task_type_filter IS NULL OR pq.task_type = task_type_filter)
    GROUP BY pq.task_type, pq.status
    ORDER BY pq.task_type, pq.status;
END;
$$ LANGUAGE plpgsql;

-- 12. Function to clean up old completed queue entries
CREATE OR REPLACE FUNCTION cleanup_old_queue_entries(days_old INTEGER DEFAULT 7)
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    DELETE FROM processing_queue
    WHERE status = 'completed'
        AND processed_at < NOW() - INTERVAL '1 day' * days_old
        AND attempts > 0;
    
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

-- 13. Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_documents_project_id ON documents(project_id);
CREATE INDEX IF NOT EXISTS idx_documents_type ON documents(document_type);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(processing_status);
CREATE INDEX IF NOT EXISTS idx_documents_created_at ON documents(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_documents_metadata ON documents USING GIN (metadata);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_chunk_index ON chunks(document_id, chunk_index);
-- Vector index for semantic search (may take time on large datasets)
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

CREATE INDEX IF NOT EXISTS idx_ai_insights_document_id ON ai_insights(document_id);
CREATE INDEX IF NOT EXISTS idx_ai_insights_project_id ON ai_insights(project_id);
CREATE INDEX IF NOT EXISTS idx_ai_insights_type ON ai_insights(insight_type);
CREATE INDEX IF NOT EXISTS idx_ai_insights_status ON ai_insights(status);

CREATE INDEX IF NOT EXISTS idx_processing_queue_status ON processing_queue(status, task_type, created_at);
CREATE INDEX IF NOT EXISTS idx_processing_queue_document ON processing_queue(document_id);
CREATE INDEX IF NOT EXISTS idx_processing_queue_attempts ON processing_queue(attempts) WHERE status IN ('pending', 'failed');

-- 14. Create a view for monitoring processing status
CREATE OR REPLACE VIEW processing_status_view AS
SELECT 
    d.id as document_id,
    d.title,
    d.project_id,
    d.created_at as document_created,
    d.processing_status,
    d.processing_error,
    
    -- Processing queue status
    pq_railway.status as railway_status,
    pq_railway.attempts as railway_attempts,
    pq_railway.railway_webhook_sent,
    pq_railway.processed_at as railway_processed_at,
    pq_railway.error_message as railway_error,
    
    -- Counts
    COALESCE(chunk_counts.chunk_count, 0) as chunks_created,
    COALESCE(insight_counts.insight_count, 0) as insights_created

FROM documents d
LEFT JOIN processing_queue pq_railway ON pq_railway.document_id = d.id AND pq_railway.task_type = 'railway_processing'
LEFT JOIN (
    SELECT document_id, COUNT(*) as chunk_count
    FROM chunks
    GROUP BY document_id
) chunk_counts ON chunk_counts.document_id = d.id
LEFT JOIN (
    SELECT document_id, COUNT(*) as insight_count
    FROM ai_insights
    GROUP BY document_id
) insight_counts ON insight_counts.document_id = d.id

WHERE d.content IS NOT NULL 
    AND LENGTH(d.content) > 100
ORDER BY d.created_at DESC;

-- 15. Test the trigger system
-- You can test by inserting a document:
/*
INSERT INTO documents (
    title,
    content,
    project_id,
    document_type
) VALUES (
    'Test Document for Railway Processing',
    'This is a test document with substantial content that should trigger the Railway API processing pipeline. It contains more than 100 characters to meet the minimum threshold for processing.',
    1,
    'document'
);
*/

-- Check processing queue after insertion:
-- SELECT * FROM processing_queue ORDER BY created_at DESC LIMIT 5;
-- SELECT * FROM processing_status_view LIMIT 5;
