# Alleato RAG Vectorization API

Enhanced vectorization API for document processing with automatic Supabase triggers and AI insights generation.

## Features

🚀 **Automatic Document Processing**: Documents added to Supabase automatically trigger vectorization and insights generation  
🧠 **AI-Powered Insights**: Extracts action items, decisions, risks, and key facts using GPT-4  
🔍 **Semantic Search**: Advanced vector search with OpenAI embeddings  
📊 **Real-time Monitoring**: Processing queue and status tracking  
⚡ **Railway Deployment**: Optimized for Railway hosting with auto-scaling  

## Architecture

- **FastAPI**: High-performance async API framework
- **Supabase**: PostgreSQL database with vector extensions  
- **OpenAI**: Embeddings (text-embedding-3-large) and GPT-4 for insights
- **Railway**: Cloud deployment and hosting
- **pgvector**: Vector similarity search

## API Endpoints

### Core Processing
- `POST /api/process-document` - Complete document processing (create + vectorize + insights)
- `POST /api/vectorize` - Vectorize existing document
- `POST /api/extract-insights` - Extract AI insights from document

### Document Management  
- `POST /api/documents` - Create new document
- `GET /api/documents/pending` - Get documents awaiting processing
- `GET /api/documents/recent` - Get recently created documents

### Search
- `POST /api/search` - Semantic or keyword search across documents

### Health & Monitoring
- `GET /health` - API health check and status
- `GET /debug/env` - Environment variables (dev only)

## Automatic Trigger Flow

1. **Document Inserted** → Supabase trigger fires
2. **Queue Created** → Document added to `processing_queue` 
3. **Railway Processing** → API processes vectorization and insights
4. **Results Stored** → Chunks and insights saved to database
5. **Status Updated** → Processing status tracked in real-time

## Setup Instructions

### 1. Database Setup (Supabase)

Execute the SQL commands in `database_trigger.sql` in your Supabase SQL editor:

```sql
-- This creates all required tables, functions, and triggers
-- for automatic document processing
```

### 2. Environment Variables

Set these in Railway deployment:

```bash
DATABASE_URL=postgresql://user:pass@host:port/dbname
OPENAI_API_KEY=sk-your-openai-key
PORT=8001
```

### 3. Deploy to Railway

The repository is configured for automatic Railway deployment:

- `railway.json` contains deployment configuration
- Pushes to GitHub trigger automatic redeployment
- API will be available at `https://rag-vectorization-api-production.up.railway.app`

### 4. Test the Integration

```python
# Test document processing
python document_processor.py test
```

## Usage Examples

### 1. Process Document via API

```bash
curl -X POST "https://rag-vectorization-api-production.up.railway.app/api/process-document" \
  -H "Content-Type: application/json" \
  -d '{
    "id": "doc-123",
    "title": "Project Meeting Notes", 
    "content": "Meeting discussed budget approval and timeline...",
    "project_id": 1,
    "document_type": "meeting"
  }'
```

### 2. Automatic Processing via Supabase

```sql
-- Simply insert a document - processing happens automatically!
INSERT INTO documents (title, content, project_id) 
VALUES ('Meeting Notes', 'Content with action items...', 1);
```

### 3. Search Documents

```bash
curl -X POST "https://rag-vectorization-api-production.up.railway.app/api/search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "budget approval timeline",
    "search_type": "semantic",
    "limit": 10
  }'
```

## Database Schema

### Key Tables

- **`documents`** - Source documents with processing status
- **`chunks`** - Vectorized content chunks for semantic search  
- **`ai_insights`** - AI-extracted insights (action items, decisions, risks)
- **`processing_queue`** - Background job queue for document processing

### Triggers

- **`trigger_railway_processing`** - Automatically queues documents for processing
- **Functions** - Queue management, status tracking, semantic search

## Monitoring & Debugging

### Check Processing Status
```sql
SELECT * FROM processing_status_view ORDER BY document_created DESC LIMIT 10;
```

### View Queue Stats
```sql
SELECT * FROM get_queue_stats();
```

### Health Check
```bash
curl https://rag-vectorization-api-production.up.railway.app/health
```

## AI Insights Generated

The system automatically extracts:

- **Action Items** - Tasks that need completion with assigned owners and due dates
- **Decisions** - Important decisions made or needed  
- **Risks** - Potential issues, blockers, or concerns
- **Facts** - Key factual information relevant to projects
- **Milestones** - Important project markers and achievements

Each insight includes:
- Confidence score (0.0-1.0)
- Severity level (low/medium/high/critical)  
- Assigned person (if mentioned)
- Due date (if specified)
- Detailed description with context

## Performance

- **Vectorization**: ~30 seconds per document
- **Insights Generation**: ~10 seconds per document  
- **Search Response**: <3 seconds average
- **Batch Processing**: 50 documents per embedding batch

## Railway Deployment

The system is optimized for Railway with:

- Automatic scaling based on load
- Health checks and monitoring
- Environment variable management  
- PostgreSQL database integration
- Continuous deployment from GitHub

## Support

For issues or questions:
1. Check the health endpoint: `/health`
2. Review processing queue: `SELECT * FROM processing_queue;`
3. Check Railway logs for detailed error information
4. Verify environment variables are configured correctly

## Version

**v2.0.0** - Enhanced with automatic triggers and AI insights generation
