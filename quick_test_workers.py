#!/usr/bin/env python3
"""
Quick Manual Worker Testing
Tests each worker quickly to identify the working one.
"""

import asyncio
import aiohttp
import json

async def quick_test_worker(worker_url: str):
    """Quick test of a single worker."""
    
    print(f"\n🧪 TESTING: {worker_url}")
    print("-" * 60)
    
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
        
        # Test basic endpoints
        endpoints = ['/', '/health', '/sync']
        
        for endpoint in endpoints:
            try:
                test_url = f"{worker_url}{endpoint}"
                async with session.get(test_url) as response:
                    if response.status == 200:
                        try:
                            data = await response.json()
                            print(f"✅ GET {endpoint}: {response.status}")
                            print(f"   Response: {json.dumps(data, indent=2)[:200]}...")
                        except:
                            text = await response.text()
                            print(f"✅ GET {endpoint}: {response.status}")
                            print(f"   Response: {text[:100]}...")
                    elif response.status == 405:
                        print(f"🔄 GET {endpoint}: {response.status} (Try POST)")
                    else:
                        print(f"❌ GET {endpoint}: {response.status}")
            except Exception as e:
                print(f"❌ GET {endpoint}: Error - {str(e)[:30]}")
        
        # Test POST sync
        try:
            sync_url = f"{worker_url}/sync"
            async with session.post(sync_url, json={}) as response:
                print(f"\n🔥 POST /sync: {response.status}")
                if response.status == 200:
                    try:
                        data = await response.json()
                        print(f"   Success! Response: {json.dumps(data, indent=2)[:300]}...")
                    except:
                        text = await response.text()
                        print(f"   Success! Response: {text[:200]}...")
                else:
                    error = await response.text()
                    print(f"   Error: {error[:100]}...")
        except Exception as e:
            print(f"❌ POST /sync: Error - {str(e)[:50]}")

async def test_all_workers_quick():
    """Quick test of all workers."""
    
    workers = [
        'https://fireflies-ingest-worker.megan-d14.workers.dev',
        'https://rag-fireflies-ingest-worker.megan-d14.workers.dev',
        'https://worker-alleato-fireflies-supabase-rag.megan-d14.workers.dev',
        'https://worker-alleato-fireflies-rag.megan-d14.workers.dev',
        'https://fireflies-rag-ingest-v2-production.megan-d14.workers.dev',
        'https://fireflies-rag-worker.megan-d14.workers.dev'
    ]
    
    print("🚀 QUICK WORKER TEST")
    print("=" * 60)
    
    for worker in workers:
        await quick_test_worker(worker)
    
    print("\n🎯 NEXT STEPS:")
    print("1. Check which worker responded successfully to /sync")
    print("2. Check Supabase meetings table for new entries")
    print("3. Configure the working worker with Railway API URL")

if __name__ == "__main__":
    asyncio.run(test_all_workers_quick())
