#!/usr/bin/env python3
"""
Cloudflare Worker Tester and Setup Script
Tests your existing workers and helps set up the correct automation.
"""

import asyncio
import aiohttp
import json
from datetime import datetime
from typing import List, Dict, Any

class CloudflareWorkerTester:
    """Test and analyze Cloudflare Workers for Fireflies automation."""
    
    def __init__(self, workers: List[str]):
        """Initialize with list of worker URLs."""
        self.workers = workers
        self.results = {}
    
    async def test_worker_endpoints(self, worker_url: str) -> Dict[str, Any]:
        """Test various endpoints on a worker to understand its purpose."""
        
        # Common endpoints to test
        endpoints = [
            '/',
            '/health', 
            '/sync',
            '/fireflies',
            '/api',
            '/docs',
            '/vectorize',
            '/meetings',
            '/cron',
            '/trigger'
        ]
        
        results = {
            'url': worker_url,
            'working_endpoints': [],
            'responses': {},
            'purpose': 'unknown',
            'capabilities': []
        }
        
        print(f"🧪 Testing Worker: {worker_url}")
        print("-" * 50)
        
        async with aiohttp.ClientSession() as session:
            for endpoint in endpoints:
                try:
                    test_url = f"{worker_url}{endpoint}"
                    async with session.get(test_url, timeout=10) as response:
                        status = response.status
                        
                        if status == 200:
                            results['working_endpoints'].append(endpoint)
                            
                            try:
                                # Try to parse as JSON
                                data = await response.json()
                                results['responses'][endpoint] = {
                                    'status': status,
                                    'type': 'json',
                                    'data': data
                                }
                                print(f"✅ {endpoint}: {status} (JSON)")
                                
                                # Analyze response to understand purpose
                                if 'fireflies' in str(data).lower():
                                    results['capabilities'].append('fireflies_integration')
                                if 'supabase' in str(data).lower():
                                    results['capabilities'].append('supabase_integration')
                                if 'vector' in str(data).lower():
                                    results['capabilities'].append('vectorization')
                                if 'sync' in str(data).lower():
                                    results['capabilities'].append('sync_functionality')
                                
                            except:
                                # Try as text
                                text = await response.text()
                                results['responses'][endpoint] = {
                                    'status': status,
                                    'type': 'text',
                                    'data': text[:500]  # Limit text length
                                }
                                print(f"✅ {endpoint}: {status} (Text)")
                                
                                # Analyze text for purpose
                                text_lower = text.lower()
                                if 'fireflies' in text_lower:
                                    results['capabilities'].append('fireflies_integration')
                                if 'supabase' in text_lower:
                                    results['capabilities'].append('supabase_integration')
                                if 'vector' in text_lower:
                                    results['capabilities'].append('vectorization')
                                
                        elif status == 404:
                            print(f"❌ {endpoint}: {status} (Not Found)")
                        else:
                            print(f"⚠️ {endpoint}: {status}")
                            
                except asyncio.TimeoutError:
                    print(f"⏱️ {endpoint}: Timeout")
                except Exception as e:
                    print(f"❌ {endpoint}: Error - {str(e)[:50]}")
        
        # Determine worker purpose based on capabilities
        if 'fireflies_integration' in results['capabilities']:
            if 'supabase_integration' in results['capabilities']:
                results['purpose'] = 'fireflies_supabase_sync'
            elif 'vectorization' in results['capabilities']:
                results['purpose'] = 'fireflies_vectorization'
            else:
                results['purpose'] = 'fireflies_only'
        elif 'vectorization' in results['capabilities']:
            results['purpose'] = 'vectorization_only'
        
        print(f"🎯 Purpose: {results['purpose']}")
        print(f"🔧 Capabilities: {', '.join(results['capabilities'])}")
        print()
        
        return results
    
    async def test_fireflies_sync_capability(self, worker_url: str) -> Dict[str, Any]:
        """Test if a worker can actually sync from Fireflies."""
        
        print(f"🔥 Testing Fireflies Sync: {worker_url}")
        print("-" * 40)
        
        # Test endpoints that might trigger sync
        sync_endpoints = [
            '/sync',
            '/fireflies/sync', 
            '/api/sync',
            '/trigger',
            '/cron'
        ]
        
        results = {
            'can_sync': False,
            'sync_endpoints': [],
            'last_sync': None,
            'error': None
        }
        
        async with aiohttp.ClientSession() as session:
            for endpoint in sync_endpoints:
                try:
                    test_url = f"{worker_url}{endpoint}"
                    
                    # Try GET first
                    async with session.get(test_url, timeout=15) as response:
                        if response.status == 200:
                            data = await response.json()
                            print(f"✅ GET {endpoint}: Success")
                            results['sync_endpoints'].append(f"GET {endpoint}")
                            
                            if 'meetings' in str(data) or 'transcripts' in str(data):
                                results['can_sync'] = True
                                
                        elif response.status == 405:  # Method not allowed, try POST
                            async with session.post(test_url, timeout=15) as post_response:
                                if post_response.status == 200:
                                    data = await post_response.json()
                                    print(f"✅ POST {endpoint}: Success")
                                    results['sync_endpoints'].append(f"POST {endpoint}")
                                    
                                    if 'meetings' in str(data) or 'transcripts' in str(data):
                                        results['can_sync'] = True
                
                except Exception as e:
                    print(f"❌ {endpoint}: {str(e)[:50]}")
        
        print(f"🎯 Can Sync: {results['can_sync']}")
        print()
        
        return results
    
    async def test_all_workers(self):
        """Test all workers and provide recommendations."""
        
        print("🚀 CLOUDFLARE WORKER ANALYSIS")
        print("=" * 60)
        print()
        
        all_results = []
        
        for worker_url in self.workers:
            # Test basic endpoints
            basic_results = await self.test_worker_endpoints(worker_url)
            
            # Test Fireflies sync capability
            sync_results = await self.test_fireflies_sync_capability(worker_url)
            
            # Combine results
            combined_results = {
                **basic_results,
                'sync_capability': sync_results
            }
            
            all_results.append(combined_results)
            self.results[worker_url] = combined_results
        
        # Provide recommendations
        self.analyze_and_recommend(all_results)
    
    def analyze_and_recommend(self, results: List[Dict[str, Any]]):
        """Analyze results and provide recommendations."""
        
        print("📊 ANALYSIS & RECOMMENDATIONS")
        print("=" * 60)
        
        fireflies_workers = []
        vectorization_workers = []
        sync_capable_workers = []
        
        for result in results:
            worker_url = result['url']
            
            if 'fireflies_integration' in result['capabilities']:
                fireflies_workers.append(worker_url)
            
            if 'vectorization' in result['capabilities']:
                vectorization_workers.append(worker_url)
            
            if result['sync_capability']['can_sync']:
                sync_capable_workers.append(worker_url)
        
        print(f"\n🔥 Fireflies Integration Workers: {len(fireflies_workers)}")
        for worker in fireflies_workers:
            print(f"   • {worker}")
        
        print(f"\n🧮 Vectorization Workers: {len(vectorization_workers)}")
        for worker in vectorization_workers:
            print(f"   • {worker}")
        
        print(f"\n🔄 Sync Capable Workers: {len(sync_capable_workers)}")
        for worker in sync_capable_workers:
            print(f"   • {worker}")
        
        # Recommendations
        print(f"\n💡 RECOMMENDATIONS:")
        print("-" * 30)
        
        if sync_capable_workers:
            recommended_worker = sync_capable_workers[0]
            print(f"✅ USE: {recommended_worker}")
            print("   This worker can sync from Fireflies")
            
            # Show how to set up automation
            print(f"\n🔧 Setup Automation:")
            print(f"1. Set up cron trigger for: {recommended_worker}")
            print("2. Configure environment variables")
            print("3. Test the sync manually first")
            
        elif fireflies_workers:
            recommended_worker = fireflies_workers[0]
            print(f"⚠️ POTENTIALLY USE: {recommended_worker}")
            print("   This worker has Fireflies integration but sync capability unclear")
            print("   You may need to modify it to add sync functionality")
            
        else:
            print("❌ NO SUITABLE WORKER FOUND")
            print("   You may need to:")
            print("   1. Deploy a new Fireflies sync worker")
            print("   2. Modify an existing worker")
            print("   3. Use the Railway API with manual triggers")
        
        # Save detailed results
        with open('/Users/meganharrison/Documents/github/alleato-rag-vectorize/worker_analysis_results.json', 'w') as f:
            json.dump(self.results, f, indent=2, default=str)
        
        print(f"\n📄 Detailed results saved to: worker_analysis_results.json")

async def main():
    """Main function to test workers."""
    
    # Your known workers
    workers = [
        'https://worker-alleato-fireflies-supabase-rag.megan-d14.workers.dev',
        'https://fireflies-ingest-worker.megan-d14.workers.dev'
    ]
    
    print("Enter any additional worker URLs (press Enter when done):")
    while True:
        additional = input("Worker URL: ").strip()
        if not additional:
            break
        if not additional.startswith('http'):
            additional = f"https://{additional}"
        workers.append(additional)
    
    tester = CloudflareWorkerTester(workers)
    await tester.test_all_workers()

if __name__ == "__main__":
    asyncio.run(main())
