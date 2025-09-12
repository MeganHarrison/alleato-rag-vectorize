#!/usr/bin/env python3
"""
Fix Existing Worker: fireflies-rag-worker
This script helps configure the existing worker to properly sync and vectorize.
"""

import asyncio
import aiohttp
import json

async def test_and_configure_existing_worker():
    """Test and configure the existing fireflies-rag-worker."""
    
    worker_url = 'https://fireflies-rag-worker.megan-d14.workers.dev'
    
    print("🔧 CONFIGURING EXISTING WORKER")
    print("=" * 50)
    print(f"Worker: {worker_url}")
    
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
        
        # Test current status
        print("\n1️⃣ Testing current worker status...")
        try:
            async with session.get(f"{worker_url}/health") as response:
                if response.status == 200:
                    data = await response.json()
                    print("✅ Worker is responding")
                    print(f"   Health data: {json.dumps(data, indent=2)}")
                else:
                    print(f"⚠️ Health check returned: {response.status}")
        except Exception as e:
            print(f"❌ Health check failed: {e}")
        
        # Test sync with force parameter
        print("\n2️⃣ Testing sync with force parameter...")
        try:
            payloads = [
                {'force': True},
                {'force': True, 'fetch_recent': True},
                {'action': 'sync', 'force': True},
                {'trigger': 'manual', 'force': True}
            ]
            
            for i, payload in enumerate(payloads):
                async with session.post(f"{worker_url}/sync", json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        print(f"✅ Sync attempt {i+1}: Success")
                        print(f"   Response: {json.dumps(data, indent=2)}")
                        
                        # Check if any transcripts were processed
                        transcripts = data.get('results', {}).get('transcripts', {})
                        if transcripts.get('total', 0) > 0:
                            print(f"🎉 SUCCESS! Processed {transcripts['total']} transcripts")
                            return True
                    else:
                        error = await response.text()
                        print(f"❌ Sync attempt {i+1}: {response.status} - {error[:100]}")
        except Exception as e:
            print(f"❌ Sync test failed: {e}")
        
        # Test different endpoints
        print("\n3️⃣ Testing alternative endpoints...")
        alt_endpoints = ['/trigger', '/fireflies', '/process', '/ingest']
        
        for endpoint in alt_endpoints:
            try:
                async with session.post(f"{worker_url}{endpoint}", json={'force': True}) as response:
                    if response.status == 200:
                        data = await response.json()
                        print(f"✅ {endpoint}: Success")
                        print(f"   Response: {json.dumps(data, indent=2)[:200]}...")
                    else:
                        print(f"❌ {endpoint}: {response.status}")
            except Exception as e:
                print(f"❌ {endpoint}: {str(e)[:30]}")
    
    return False

async def trigger_vectorization_on_existing_meetings():
    """Trigger vectorization on meetings that already exist in Supabase."""
    
    print("\n4️⃣ TRIGGERING VECTORIZATION ON EXISTING MEETINGS")
    print("-" * 50)
    
    railway_api = 'https://alleato-rag-vectorize-production.up.railway.app'
    
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        
        # Get pending documents from Railway API
        try:
            async with session.get(f"{railway_api}/api/documents/pending") as response:
                if response.status == 200:
                    data = await response.json()
                    pending_docs = data.get('documents', [])
                    
                    if pending_docs:
                        print(f"📄 Found {len(pending_docs)} pending documents")
                        
                        # Trigger vectorization for each
                        for doc in pending_docs[:5]:  # Limit to first 5
                            doc_id = doc.get('id')
                            title = doc.get('title', 'Unknown')
                            
                            try:
                                vectorize_payload = {
                                    'document_id': doc_id,
                                    'document_type': 'meeting',
                                    'force_revectorize': False,
                                    'use_intelligent_chunking': True
                                }
                                
                                async with session.post(f"{railway_api}/api/vectorize", 
                                                      json=vectorize_payload) as vec_response:
                                    if vec_response.status == 200:
                                        result = await vec_response.json()
                                        print(f"✅ Vectorized: {title}")
                                        print(f"   Chunks: {result.get('chunks_created', 0)}")
                                        print(f"   Embeddings: {result.get('embeddings_generated', 0)}")
                                    else:
                                        error = await vec_response.text()
                                        print(f"❌ Failed to vectorize {title}: {error[:100]}")
                                        
                            except Exception as e:
                                print(f"❌ Error vectorizing {title}: {str(e)[:50]}")
                    else:
                        print("ℹ️ No pending documents found")
                else:
                    print(f"❌ Failed to get pending documents: {response.status}")
                    
        except Exception as e:
            print(f"❌ Error checking pending documents: {e}")

async def main():
    """Main function."""
    
    print("🚀 FIXING EXISTING FIREFLIES WORKER")
    print("Attempting to make fireflies-rag-worker sync properly...")
    print()
    
    # Test and configure existing worker
    worker_working = await test_and_configure_existing_worker()
    
    # If worker isn't syncing new meetings, at least vectorize existing ones
    if not worker_working:
        print("\n💡 Worker isn't syncing new meetings, but let's vectorize existing ones...")
        await trigger_vectorization_on_existing_meetings()
    
    print(f"\n🎯 SUMMARY:")
    if worker_working:
        print("✅ Worker is now syncing meetings from Fireflies!")
        print("✅ Set up cron job to run this hourly")
    else:
        print("⚠️ Worker needs manual configuration or environment variables")
        print("💡 Alternative: Deploy new worker from cloudflare-worker/ directory")
    
    print(f"\n📋 NEXT STEPS:")
    print("1. Check Supabase for new meetings")
    print("2. Verify embeddings are being created") 
    print("3. Set up hourly automation")

if __name__ == "__main__":
    asyncio.run(main())
