-- Supabase Database Trigger for Automatic Insight Generation
-- This calls the Edge Function automatically when documents are vectorized

-- Create function to call Edge Function
CREATE OR REPLACE FUNCTION trigger_insights_generation()
RETURNS TRIGGER AS $$
DECLARE
  response_data jsonb;
BEGIN
  -- Only trigger for completed documents with substantial content
  IF NEW.processing_status = 'completed' AND 
     NEW.content IS NOT NULL AND 
     LENGTH(NEW.content) > 100 THEN
    
    -- Call the Edge Function asynchronously
    BEGIN
      -- Use pg_net extension to make HTTP request (if available)
      -- Otherwise, use pg_notify for external processing
      
      PERFORM pg_notify(
        'generate_insights',
        json_build_object(
          'document_id', NEW.id,
          'title', NEW.title,
          'created_at', NEW.created_at
        )::text
      );
      
      -- Log the trigger
      INSERT INTO insight_generation_log (document_id, triggered_at, status)
      VALUES (NEW.id, NOW(), 'triggered')
      ON CONFLICT (document_id) DO UPDATE SET
        triggered_at = NOW(),
        status = 'triggered';
        
    EXCEPTION WHEN OTHERS THEN
      -- Log errors but don't fail the document update
      INSERT INTO insight_generation_log (document_id, triggered_at, status, error_message)
      VALUES (NEW.id, NOW(), 'error', SQLERRM)
      ON CONFLICT (document_id) DO UPDATE SET
        triggered_at = NOW(),
        status = 'error',
        error_message = SQLERRM;
    END;
  END IF;
  
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create log table for tracking
CREATE TABLE IF NOT EXISTS insight_generation_log (
  document_id UUID PRIMARY KEY REFERENCES documents(id),
  triggered_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  status TEXT DEFAULT 'pending' CHECK (status IN ('triggered', 'processing', 'completed', 'error')),
  error_message TEXT,
  insights_generated INTEGER DEFAULT 0,
  processed_at TIMESTAMP WITH TIME ZONE
);

-- Create the trigger
DROP TRIGGER IF EXISTS auto_generate_insights ON documents;
CREATE TRIGGER auto_generate_insights
  AFTER UPDATE ON documents
  FOR EACH ROW
  WHEN (NEW.processing_status = 'completed' AND OLD.processing_status != 'completed')
  EXECUTE FUNCTION trigger_insights_generation();

-- Alternative: Use Supabase webhooks (manual setup required)
-- Go to Supabase Dashboard > Database > Webhooks
-- Create webhook pointing to your Edge Function:
-- Table: documents
-- Events: UPDATE
-- Conditions: processing_status = 'completed'
-- URL: https://your-project.supabase.co/functions/v1/generate-insights

-- View to monitor insight generation
CREATE OR REPLACE VIEW insights_generation_status AS
SELECT 
  d.id,
  d.title,
  d.created_at as document_created,
  d.processing_status,
  igl.triggered_at,
  igl.status as insight_status,
  igl.insights_generated,
  igl.error_message,
  CASE 
    WHEN igl.status = 'completed' THEN '✅ Complete'
    WHEN igl.status = 'error' THEN '❌ Error'
    WHEN igl.status = 'processing' THEN '🔄 Processing'
    WHEN igl.status = 'triggered' THEN '⏳ Triggered'
    ELSE '⚪ Pending'
  END as display_status
FROM documents d
LEFT JOIN insight_generation_log igl ON igl.document_id = d.id
WHERE d.created_at > NOW() - INTERVAL '7 days'
ORDER BY d.created_at DESC;

-- Check status with:
-- SELECT * FROM insights_generation_status;
