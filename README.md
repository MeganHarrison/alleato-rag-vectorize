# 🏗️ Alleato RAG Vectorization System

**Your strategic ally - Connecting every project, initiative, and insight**

A comprehensive RAG (Retrieval-Augmented Generation) system for construction project management, featuring enhanced cross-project intelligence that connects client projects with internal business operations.

## 🎯 **What This System Does**

- **📄 Document Vectorization**: Converts meeting transcripts and documents into searchable embeddings
- **🧠 Cross-Project Intelligence**: Links client projects with internal initiatives (hiring, process improvements, etc.)  
- **💡 Automated Insights**: Extracts action items, decisions, risks, and strategic patterns
- **🤖 Strategic PM Chat**: AI-powered project management assistant with institutional memory
- **📊 Real-time Processing**: Automatic processing of new documents and insight generation

## 🏗️ **Architecture Overview**

```
Documents/Meetings → Vectorization → Cross-Project Analysis → Insights → AI Chat
       ↓                  ↓                    ↓             ↓         ↓
   Raw Content      Embeddings         Project & Initiative  Action   Strategic
   (Fireflies)      (OpenAI)          Connections           Items     Responses
```

## 📁 **Repository Structure**

```
alleato-rag-vectorize/
├── 🤖 services/              # Core microservices
│   ├── vectorize/            # Document vectorization service  
│   └── insights/             # AI insights generation service
├── 🔧 scripts/               # Utility and maintenance scripts
├── 🚀 deployment/            # Deployment configs (Railway, Vercel)
├── 🧪 tests/                 # Test files and validation scripts
├── 📚 docs/                  # Documentation and guides
├── 🏛️ supabase/              # Edge functions and SQL schemas
│   ├── functions/            # Supabase Edge Functions
│   └── *.sql                # Database schemas and triggers
├── 🛠️ shared/                # Shared utilities and configurations
├── ⚙️ .github/workflows/     # GitHub Actions for automation
└── 📦 archive/               # Deprecated files (organized)
```

## 🚀 **Quick Start**

### **Prerequisites**
- Python 3.11+
- Supabase account
- OpenAI API key
- Railway account (for deployment)

### **1. Clone and Setup**
```bash
git clone https://github.com/MeganHarrison/alleato-rag-vectorize.git
cd alleato-rag-vectorize
pip install -r requirements.txt
```

### **2. Environment Variables**
```bash
cp .env.example .env
# Edit .env with your credentials:
# DATABASE_URL=your_supabase_connection_string
# OPENAI_API_KEY=your_openai_key
```

### **3. Database Setup**
Run the SQL files in your Supabase SQL Editor:
```sql
-- 1. Core schema
-- (Run the SQL files in supabase/ directory)

-- 2. Create initiatives table for internal operations
-- (Run supabase/initiatives-schema.sql)
```

### **4. Deploy Services**

**Option A: Railway (Recommended)**
- Deploy `services/vectorize/` and `services/insights/` as separate Railway services
- Set environment variables in Railway dashboard

**Option B: Supabase Edge Functions**
```bash
supabase link --project-ref your-project-id
supabase functions deploy generate-insights --no-verify-jwt
```

## 💡 **Key Features**

### **📊 Cross-Project Intelligence**
- **Client Projects**: Revenue-generating construction projects
- **Internal Initiatives**: Hiring, process improvements, compliance, training
- **Strategic Connections**: Links project delays to internal capacity issues

### **🤖 Enhanced PM Assistant (ALLY)**
Your strategic PM partner with the personality of a veteran who:
- Connects dots across projects AND initiatives  
- Surfaces root causes spanning both domains
- Provides direct, actionable insights with institutional memory
- Speaks with quiet confidence: *"The Johnston delays? That's our hiring crisis hitting client work again..."*

### **⚡ Automated Processing**
- **GitHub Actions**: Scheduled insight generation every 2 hours
- **Database Triggers**: Real-time processing of new documents
- **Edge Functions**: Serverless insight extraction

## 🛠️ **Core Scripts**

### **Maintenance & Monitoring**
- `scripts/quick_status_check.py` - Check insight generation status
- `scripts/manual_insights_processing.py` - Force process recent documents  
- `scripts/enhanced_cross_project_intelligence.py` - Core intelligence engine

### **Deployment & Testing**
- `deployment/force_railway_update.py` - Fix Railway sync issues
- `tests/coordinated_test.py` - End-to-end system validation

## 📈 **Usage Examples**

### **Strategic Queries for ALLY**
- *"What should I focus on today?"*
- *"How are our projects doing?"* 
- *"Show me recent updates"*
- *"What needs my attention?"*

### **Sample ALLY Responses**
```
Query: "Why are multiple projects behind?"

ALLY: "Look, I see the pattern - Johnston, Thompson, and Riverside all hit 
the same resource wall. It's not permits, it's people. Our senior dev hiring 
initiative has been 'almost done' for three months while projects burn budget 
on delays. The construction issues are symptoms - the staffing crisis is the 
disease."
```

## 🔧 **Troubleshooting**

### **No Insights Generated**
1. Check if insight services are running on Railway
2. Verify OpenAI API key and billing  
3. Run: `python3 scripts/quick_status_check.py`

### **Vectorization Issues**
1. Check database connection string
2. Verify document content quality
3. Run: `python3 scripts/check_database_status.py`

### **Railway Deployment Problems**
1. Check GitHub webhook settings
2. Run: `python3 deployment/force_railway_update.py`

## 📊 **Monitoring**

### **Check System Health**
```sql
-- Recent insights generated
SELECT COUNT(*) FROM project_insights WHERE created_at > NOW() - INTERVAL '24 hours';
SELECT COUNT(*) FROM initiative_insights WHERE created_at > NOW() - INTERVAL '24 hours';

-- Documents without insights  
SELECT COUNT(*) FROM documents d
LEFT JOIN project_insights pi ON pi.meeting_id = d.id::text
WHERE d.processing_status = 'completed' AND pi.id IS NULL;
```

## 🤝 **Contributing**

1. Keep the organized structure - don't dump files in root
2. Add new utilities to appropriate directories
3. Update this README when adding features
4. Test your changes with the validation scripts

## 📞 **Support**

- Check `docs/` for detailed setup guides
- Run diagnostic scripts in `scripts/` for troubleshooting  
- Review `tests/` for validation procedures

---

**Built for Alleato Construction - Your strategic ally connecting every project, initiative, and insight** 🏗️✨
