# Complete Setup Guide for Alleato RAG Vectorization with Supabase Triggers

## 🎯 Overview

This guide will set up automatic document processing that triggers when new rows are added to the `documents` table in Supabase. The system will automatically:

1. **Vectorize** document content using OpenAI embeddings
2. **Generate AI insights** (action items, decisions, risks, facts)
3. **Store results** in `chunks` and `ai_insights` tables
4. **Assign project_id** to all generated insights

## 🚀 Quick Start

### 1. Database Setup (Supabase)

Execute the SQL in `database_trigger.sql` in your Supabase SQL editor:

```sql
-- Copy and paste the entire contents of database_trigger.sql
-- This creates tables, triggers, and functions
```

### 2. Railway Deployment

The repository is already configured for Railway deployment:

- Environment variables needed: `DATABASE_URL`, `OPENAI_API_KEY`
- Push to GitHub triggers automatic redeployment
- API will be at: `https://rag-vectorization-api-production.up.railway.app`

### 3. Test the Integration

```bash
# Make test script executable (already done)
chmod +x quick_railway_test.sh

# Run the test
./quick_railway_test.sh
```

## ⚙️ How the Trigger System Works

### 1. Document Insertion Triggers Processing

```sql
-- When you insert a document into Supabase:
INSERT INTO documents (
    title, 
    content, 
    project_id, 
    document_type
) VALUES (
    'Meeting Notes - Project Alpha',
    'Meeting discussed budget approval. Action items: Complete environmental assessment by Dec 15. Decision: Approved additional $50k for safety measures. Risk: Weather delays could impact timeline.',
    1,
    'meeting'
);
```

### 2. Automatic Processing Pipeline

1. **Database Trigger Fires** → `trigger_railway_processing()`
2. **Queue Entry Created** → Document added to `processing_queue`
3. **Railway API Called** → Processes vectorization and insights
4. **Results Stored** → Chunks and insights saved with project_id

### 3. Results Generated

**Chunks Table** (for semantic search):
- Document content split into ~1000 character chunks
- Each chunk gets OpenAI embedding (1536 dimensions)
- Stored with project_id for filtering

**AI Insights Table** (action items, decisions, risks):
- Action Item: "Complete environmental assessment by Dec 15"
- Decision: "Approved additional $50k for safety measures"  
- Risk: "Weather delays could impact timeline"
- All insights assigned to project_id = 1

## 📊 Monitoring & Testing

### Check Processing Status

```sql
-- View processing status for all documents
SELECT * FROM processing_status_view 
ORDER BY document_created DESC LIMIT 10;

-- Check queue statistics
SELECT * FROM get_queue_stats();

-- View recent insights
SELECT 
    ai.title,
    ai.insight_type,
    ai.description,
    ai.project_id,
    d.title as document_title
FROM ai_insights ai
JOIN documents d ON d.id = ai.document_id
ORDER BY ai.created_at DESC
LIMIT 10;
```

### Test Document Processing

```python
# Test via Railway API
python document_processor.py test

# Test webhook simulation  
python -c "
import requests
response = requests.post('https://rag-vectorization-api-production.up.railway.app/test/webhook')
print(response.json())
"
```

## 🔍 Search Capabilities

### Semantic Search

```sql
-- Search for documents about "budget approval"
SELECT * FROM match_chunks(
    (SELECT embedding FROM chunks WHERE content ILIKE '%budget%' LIMIT 1),
    0.3,  -- similarity threshold
    10,   -- max results
    1     -- project_id filter (optional)
);
```

### API Search

```bash
# Semantic search via API
curl -X POST "https://rag-vectorization-api-production.up.railway.app/api/search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "budget approval timeline",
    "search_type": "semantic",
    "project_id": 1,
    "limit": 10
  }'
```

## 🛠 Environment Configuration

### Required Environment Variables

```bash
# Railway deployment
DATABASE_URL=postgresql://user:pass@host:port/dbname
OPENAI_API_KEY=sk-your-openai-api-key
PORT=8001

# Optional webhook security
SUPABASE_WEBHOOK_SECRET=your-webhook-secret
RAILWAY_VECTORIZATION_API_URL=https://rag-vectorization-api-production.up.railway.app
```

### Supabase RLS Policies (Optional)

```sql
-- Enable RLS if needed
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_insights ENABLE ROW LEVEL SECURITY;

-- Example policies (adjust based on your auth setup)
CREATE POLICY "Users can read own project documents" ON documents
    FOR SELECT USING (auth.uid()::text = ANY(project_users));
```

## 📈 Performance & Scaling

### Expected Performance
- **Vectorization**: ~30 seconds per document
- **Insights Generation**: ~10 seconds per document
- **Search Response**: <3 seconds
- **Concurrent Processing**: 5-10 documents simultaneously

### Scaling Considerations
- Railway auto-scales based on load
- Database connection pooling (2-10 connections)
- OpenAI API rate limiting (50 requests/minute)
- Vector index optimization for large datasets

## 🚨 Troubleshooting

### Common Issues

1. **Documents not processing**
   ```sql
   -- Check if triggers are enabled
   SELECT * FROM pg_trigger WHERE tgname = 'trigger_railway_processing';
   
   -- Check processing queue
   SELECT * FROM processing_queue WHERE status = 'failed';
   ```

2. **Railway API not responding**
   ```bash
   # Check health endpoint
   curl https://rag-vectorization-api-production.up.railway.app/health
   ```

3. **Embedding generation fails**
   - Verify `OPENAI_API_KEY` is set correctly
   - Check OpenAI API quotas and rate limits
   - Review Railway logs for detailed errors

### Debug Steps

1. **Test Railway API directly**:
   ```bash
   ./quick_railway_test.sh
   ```

2. **Check database connectivity**:
   ```sql
   SELECT 1; -- Should return 1 if connected
   ```

3. **Verify triggers are working**:
   ```sql
   -- Insert test document
   INSERT INTO documents (title, content, project_id) 
   VALUES ('Test', 'Test content with enough characters to trigger processing', 1);
   
   -- Check if queue entry was created
   SELECT * FROM processing_queue ORDER BY created_at DESC LIMIT 1;
   ```

4. **Monitor processing in real-time**:
   ```sql
   -- Watch the processing queue
   SELECT 
       task_type,
       status,
       COUNT(*) as count,
       MIN(created_at) as oldest
   FROM processing_queue 
   GROUP BY task_type, status
   ORDER BY task_type, status;
   ```

## 🎉 Success Criteria

Your system is working correctly when:

✅ **Documents trigger processing** - New documents automatically appear in `processing_queue`  
✅ **Vectorization completes** - Chunks with embeddings are created in `chunks` table  
✅ **Insights are generated** - AI insights appear in `ai_insights` table with correct project_id  
✅ **Search works** - Semantic search returns relevant results  
✅ **Status tracking** - `processing_status_view` shows completed documents  

## 📞 Support

If you encounter issues:

1. Check the **Railway logs** for detailed error messages
2. Verify **environment variables** are set correctly  
3. Test **database connectivity** and trigger functionality
4. Review **OpenAI API usage** and rate limits
5. Check **Supabase database** for proper schema setup

The system is designed to be resilient with automatic retries and comprehensive error logging to help diagnose any issues quickly.
