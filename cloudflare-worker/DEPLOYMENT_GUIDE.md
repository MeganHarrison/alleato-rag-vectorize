# 🚀 CLOUDFLARE WORKER DEPLOYMENT GUIDE

## 📁 Files Created:
- `src/index.js` - Main worker code
- `wrangler.toml` - Worker configuration  
- `package.json` - Node.js dependencies

## 🔧 Setup Steps:

### 1. Install Wrangler CLI
```bash
npm install -g wrangler
```

### 2. Login to Cloudflare
```bash
wrangler login
```

### 3. Set Environment Variables
```bash
cd cloudflare-worker

# Set secrets (will prompt for values)
wrangler secret put FIREFLIES_API_KEY
wrangler secret put SUPABASE_URL
wrangler secret put SUPABASE_SERVICE_KEY
```

### 4. Deploy Worker
```bash
wrangler deploy
```

### 5. Test Worker
```bash
# Test health endpoint
curl https://fireflies-sync-automation.your-subdomain.workers.dev/health

# Manual sync trigger
curl -X POST https://fireflies-sync-automation.your-subdomain.workers.dev/sync
```

## 🔄 Automation
The worker is configured with a cron trigger to run every hour automatically.

## 🔧 Environment Variables Needed:
- `FIREFLIES_API_KEY`: Your Fireflies API key
- `SUPABASE_URL`: https://lgveqfnpkxvzbnnwuled.supabase.co  
- `SUPABASE_SERVICE_KEY`: Your Supabase service role key
- `VECTORIZATION_API_URL`: https://alleato-rag-vectorize-production.up.railway.app

## 📊 Monitoring
- Check worker logs: `wrangler tail`
- Monitor cron triggers in Cloudflare dashboard
- Test endpoints manually for debugging
