# Railway Deployment Quick Fix Guide

## ✅ FILES UPDATED

The following files have been updated to be Railway-compatible:

1. **`railway.json`** - Already correct (points to `services.vectorize.main:app`)
2. **`shared/utils/db_utils.py`** - Updated with Railway-compatible database connection handling
3. **`services/vectorize/main.py`** - Updated with Railway-compatible initialization
4. **`test_railway_fixes.py`** - Test script to verify the fixes

## 🚀 RAILWAY DEPLOYMENT STEPS

### Step 1: Setup PostgreSQL Database

1. Go to [Railway Dashboard](https://railway.app/dashboard)
2. Click **"New Project"**
3. Add **PostgreSQL** service first:
   - Click **"Add Service"** → **"Database"** → **"PostgreSQL"**
   - Wait for database to deploy
   - Copy the `DATABASE_URL` from the PostgreSQL service variables

### Step 2: Deploy Your Application

1. In the same project, add your application:
   - Click **"Add Service"** → **"GitHub Repo"**
   - Select your `alleato-rag-vectorize` repository
   - Railway will auto-detect the `railway.json` configuration

### Step 3: Configure Environment Variables

In your application service, add these environment variables:

```
DATABASE_URL=postgresql://user:pass@host:port/db
OPENAI_API_KEY=your_openai_api_key_here
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
```

**Important**: Use the `DATABASE_URL` from your PostgreSQL service (Step 1).

### Step 4: Verify Deployment

1. Wait for deployment to complete
2. Check the logs - you should see:
   ```
   INFO: Vectorization API started successfully
   INFO: Uvicorn running on http://0.0.0.0:8080
   ```
3. Test the health endpoint: `https://your-app.railway.app/health`

## 🧪 LOCAL TESTING

Before deploying, test locally:

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export DATABASE_URL=your_database_url
export OPENAI_API_KEY=your_api_key

# Run the test script
python test_railway_fixes.py

# If tests pass, start the service
uvicorn services.vectorize.main:app --host 0.0.0.0 --port 8080
```

## 🔧 KEY FIXES APPLIED

1. **Database Connection Retry Logic**: Added retry mechanisms for Railway's network connectivity
2. **Graceful Startup**: Service starts even if database isn't immediately available
3. **Railway-Specific Configuration**: Optimized connection pool settings
4. **Error Handling**: Better error messages and fallback behavior
5. **Health Checks**: Enhanced health endpoint with database status

## 📋 EXPECTED ENDPOINTS

After successful deployment:

- **Health Check**: `GET /health`
- **Root**: `GET /`
- **Vectorize Document**: `POST /api/vectorize`
- **Search Documents**: `POST /api/search`
- **Extract Insights**: `POST /api/extract-insights`
- **Pending Documents**: `GET /api/documents/pending`

## 🐛 TROUBLESHOOTING

### If Database Connection Still Fails:

1. **Check DATABASE_URL**: Ensure it's correctly copied from PostgreSQL service
2. **Network Issues**: Railway may take a few minutes for internal networking
3. **Check Logs**: Look for specific error messages in Railway dashboard

### If Service Won't Start:

1. **Check Environment Variables**: Ensure all required vars are set
2. **Review Logs**: Check Railway deployment logs for import errors
3. **Test Locally**: Run `python test_railway_fixes.py` locally first

## ✅ SUCCESS INDICATORS

Your deployment is working when:

- Health endpoint returns `{"status": "healthy"}`
- Database shows `"connected"` in health check
- No more "Network is unreachable" errors in logs
- All API endpoints respond correctly

## 🎯 NEXT STEPS

Once deployed successfully:

1. **Test the vectorization endpoint** with a sample document
2. **Set up your data ingestion** to call the Railway endpoints
3. **Monitor the logs** for any performance issues
4. **Add PostgreSQL extensions** if needed (vector, uuid-ossp)

---

**Need Help?** Check the Railway logs for specific error messages and compare them against this guide.
