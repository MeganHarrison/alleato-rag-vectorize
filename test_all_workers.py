#!/usr/bin/env python3
"""
Comprehensive Cloudflare Worker Tester
Tests all 6 Fireflies workers to find which one saves to Supabase correctly.
"""

import asyncio
import aiohttp
import json
import time
from datetime import datetime
from typing import List, Dict, Any

class WorkerTester:
    """Test all Cloudflare Workers comprehensively."""
    
    def __init__(self):
        self.workers = [
            'https://fireflies-ingest-worker.megan-d14.workers.dev',
            'https://rag-fireflies-ingest-worker.megan-d14.workers.dev', 
            'https://worker-alleato-fireflies-supabase-rag.megan-d14.workers.dev',
            'https://worker-alleato-fireflies-rag.megan-d14.workers.dev',
            'https://fireflies-rag-ingest-v2-production.megan-d14.workers.dev',
            'https://fireflies-rag-worker.megan-d14.workers.dev'
        ]
        self.results = {}
    
    async def test_worker_comprehensive(self, worker_url: str) -> Dict[str, Any]:
        """Comprehensively test a single worker."""
        
        print(f"\n🧪 TESTING: {worker_url}")
        print("=" * 80)
        
        result = {
            'url': worker_url,
            'basic_health': {},
            'endpoints': {},
            'capabilities': [],
            'sync_test': {},
            'recommendation': 'unknown'
        }
        
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            
            # Test 1: Basic Health Check
            await self.test_basic_endpoints(session, worker_url, result)
            
            # Test 2: Sync Capability
            await self.test_sync_capability(session, worker_url, result)
            
            # Test 3: Response Analysis
            self.analyze_worker_capabilities(result)
        
        return result
    
    async def test_basic_endpoints(self, session: aiohttp.ClientSession, worker_url: str, result: Dict):
        """Test basic endpoints on the worker."""
        
        endpoints = [
            '/',
            '/health', 
            '/sync',
            '/fireflies',
            '/api',
            '/docs',
            '/trigger',
            '/ingest',
            '/process'
        ]
        
        print("🔍 Testing Basic Endpoints:")
        
        for endpoint in endpoints:
            try:
                test_url = f"{worker_url}{endpoint}"
                async with session.get(test_url) as response:
                    status = response.status
                    
                    endpoint_result = {
                        'status': status,
                        'content_type': response.headers.get('content-type', ''),
                        'response_size': 0,
                        'data': None
                    }
                    
                    if status == 200:
                        try:
                            if 'application/json' in response.headers.get('content-type', ''):
                                data = await response.json()
                                endpoint_result['data'] = data
                                endpoint_result['response_size'] = len(str(data))
                                print(f"  ✅ {endpoint}: {status} (JSON, {len(str(data))} chars)")
                            else:
                                text = await response.text()
                                endpoint_result['data'] = text[:500] if text else ''
                                endpoint_result['response_size'] = len(text)
                                print(f"  ✅ {endpoint}: {status} (Text, {len(text)} chars)")
                        except Exception as e:
                            print(f"  ⚠️ {endpoint}: {status} (Parse error: {str(e)[:30]})")
                    
                    elif status == 404:
                        print(f"  ❌ {endpoint}: {status} (Not Found)")
                    elif status == 405:
                        print(f"  🔄 {endpoint}: {status} (Method Not Allowed - try POST)")
                    else:
                        print(f"  ⚠️ {endpoint}: {status}")
                    
                    result['endpoints'][endpoint] = endpoint_result
                    
            except asyncio.TimeoutError:
                print(f"  ⏱️ {endpoint}: Timeout")
                result['endpoints'][endpoint] = {'status': 'timeout'}
            except Exception as e:
                print(f"  ❌ {endpoint}: Error - {str(e)[:50]}")
                result['endpoints'][endpoint] = {'status': 'error', 'error': str(e)}
    
    async def test_sync_capability(self, session: aiohttp.ClientSession, worker_url: str, result: Dict):
        """Test the worker's sync capability with both GET and POST."""
        
        print("\n🔄 Testing Sync Capability:")
        
        sync_endpoints = ['/sync', '/fireflies', '/ingest', '/trigger', '/process']
        
        for endpoint in sync_endpoints:
            test_url = f"{worker_url}{endpoint}"
            
            # Test GET first
            try:
                async with session.get(test_url) as response:
                    if response.status == 200:
                        try:
                            data = await response.json()
                            print(f"  ✅ GET {endpoint}: Success")
                            result['sync_test'][f"GET_{endpoint}"] = {
                                'status': 200,
                                'data': data,
                                'method': 'GET'
                            }
                        except:
                            text = await response.text()
                            print(f"  ✅ GET {endpoint}: Success (Text)")
                            result['sync_test'][f"GET_{endpoint}"] = {
                                'status': 200,
                                'data': text[:200],
                                'method': 'GET'
                            }
                    elif response.status == 405:
                        print(f"  🔄 GET {endpoint}: Method not allowed, trying POST...")
            except Exception as e:
                print(f"  ❌ GET {endpoint}: {str(e)[:30]}")
            
            # Test POST
            try:
                # Try different POST payloads
                payloads = [
                    {},  # Empty payload
                    {'action': 'sync'},
                    {'trigger': 'manual'},
                    {'force': True}
                ]
                
                for i, payload in enumerate(payloads):
                    try:
                        async with session.post(test_url, json=payload) as response:
                            if response.status == 200:
                                try:
                                    data = await response.json()
                                    print(f"  ✅ POST {endpoint}: Success (payload {i})")
                                    result['sync_test'][f"POST_{endpoint}_payload_{i}"] = {
                                        'status': 200,
                                        'data': data,
                                        'method': 'POST',
                                        'payload': payload
                                    }
                                    break  # Success, no need to try other payloads
                                except:
                                    text = await response.text()
                                    print(f"  ✅ POST {endpoint}: Success (Text, payload {i})")
                                    result['sync_test'][f"POST_{endpoint}_payload_{i}"] = {
                                        'status': 200,
                                        'data': text[:200],
                                        'method': 'POST',
                                        'payload': payload
                                    }
                                    break
                            elif response.status == 404:
                                if i == 0:  # Only log on first attempt
                                    print(f"  ❌ POST {endpoint}: Not Found")
                            elif response.status >= 500:
                                if i == 0:
                                    print(f"  🔥 POST {endpoint}: Server Error ({response.status})")
                        
                    except Exception as e:
                        if i == 0:  # Only log on first attempt
                            print(f"  ❌ POST {endpoint}: {str(e)[:30]}")
                        
            except Exception as e:
                print(f"  ❌ POST {endpoint}: {str(e)[:30]}")
    
    def analyze_worker_capabilities(self, result: Dict):
        """Analyze the worker's capabilities based on responses."""
        
        print("\n📊 Analysis:")
        
        capabilities = []
        all_responses = ''
        
        # Collect all response data
        for endpoint_data in result['endpoints'].values():
            if endpoint_data.get('data'):
                all_responses += str(endpoint_data['data']).lower()
        
        for sync_data in result['sync_test'].values():
            if sync_data.get('data'):
                all_responses += str(sync_data['data']).lower()
        
        # Analyze capabilities
        if 'fireflies' in all_responses:
            capabilities.append('fireflies_integration')
            print("  🔥 Fireflies integration detected")
        
        if 'supabase' in all_responses:
            capabilities.append('supabase_integration')
            print("  🗄️ Supabase integration detected")
        
        if any(word in all_responses for word in ['sync', 'ingest', 'process']):
            capabilities.append('sync_functionality')
            print("  🔄 Sync functionality detected")
        
        if any(word in all_responses for word in ['meeting', 'transcript', 'conversation']):
            capabilities.append('meeting_processing')
            print("  📝 Meeting processing detected")
        
        if 'vector' in all_responses or 'embed' in all_responses:
            capabilities.append('vectorization')
            print("  🧮 Vectorization capability detected")
        
        # Check for successful sync responses
        successful_syncs = []
        for key, sync_data in result['sync_test'].items():
            if sync_data.get('status') == 200:
                successful_syncs.append(key)
        
        if successful_syncs:
            capabilities.append('working_sync_endpoint')
            print(f"  ✅ Working sync endpoints: {len(successful_syncs)}")
        
        result['capabilities'] = capabilities
        
        # Make recommendation
        if 'fireflies_integration' in capabilities and 'supabase_integration' in capabilities:
            if 'working_sync_endpoint' in capabilities:
                result['recommendation'] = 'EXCELLENT - Use this worker!'
                print("  🌟 RECOMMENDATION: EXCELLENT - This worker has everything!")
            else:
                result['recommendation'] = 'GOOD - May need sync trigger configuration'
                print("  👍 RECOMMENDATION: GOOD - Has integrations, check sync setup")
        elif 'fireflies_integration' in capabilities:
            result['recommendation'] = 'MODERATE - Has Fireflies but missing Supabase?'
            print("  🤔 RECOMMENDATION: MODERATE - Has Fireflies integration")
        else:
            result['recommendation'] = 'POOR - Limited or no relevant functionality'
            print("  👎 RECOMMENDATION: POOR - Limited functionality detected")
    
    async def trigger_all_workers_manual_sync(self):
        """Manually trigger sync on all workers that seem capable."""
        
        print("\n🚀 MANUAL SYNC TRIGGER TEST")
        print("=" * 60)
        
        # Test all workers first
        print("Phase 1: Testing all workers...")
        all_results = []
        
        for worker_url in self.workers:
            result = await self.test_worker_comprehensive(worker_url)
            all_results.append(result)
            self.results[worker_url] = result
        
        # Find candidates for manual sync
        sync_candidates = []
        for result in all_results:
            if result['recommendation'].startswith('EXCELLENT') or result['recommendation'].startswith('GOOD'):
                sync_candidates.append(result)
        
        print(f"\n🎯 Phase 2: Manual sync test on {len(sync_candidates)} promising workers...")
        
        for candidate in sync_candidates:
            await self.manual_sync_test(candidate)
        
        # Summary
        self.print_final_summary(all_results)
    
    async def manual_sync_test(self, worker_result: Dict):
        """Perform a manual sync test on a promising worker."""
        
        worker_url = worker_result['url']
        print(f"\n🔥 MANUAL SYNC: {worker_url}")
        print("-" * 50)
        
        # Find the best sync endpoint
        working_endpoints = []
        for key, sync_data in worker_result['sync_test'].items():
            if sync_data.get('status') == 200:
                working_endpoints.append((key, sync_data))
        
        if not working_endpoints:
            print("  ❌ No working sync endpoints found")
            return
        
        # Try the most promising endpoint
        best_endpoint = working_endpoints[0]
        endpoint_name = best_endpoint[0]
        endpoint_data = best_endpoint[1]
        
        print(f"  🎯 Using endpoint: {endpoint_name}")
        
        # Trigger sync
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
            try:
                endpoint_path = endpoint_name.split('_')[1]  # Extract path from "POST_/sync_payload_0"
                test_url = f"{worker_url}{endpoint_path}"
                payload = endpoint_data.get('payload', {})
                method = endpoint_data.get('method', 'POST')
                
                print(f"  📤 Triggering {method} {endpoint_path} with payload: {payload}")
                
                if method == 'POST':
                    async with session.post(test_url, json=payload) as response:
                        await self.process_sync_response(response, worker_url)
                else:
                    async with session.get(test_url) as response:
                        await self.process_sync_response(response, worker_url)
                
            except Exception as e:
                print(f"  ❌ Sync trigger failed: {str(e)}")
    
    async def process_sync_response(self, response: aiohttp.ClientResponse, worker_url: str):
        """Process the response from a sync trigger."""
        
        print(f"  📥 Response: {response.status}")
        
        try:
            if response.status == 200:
                content_type = response.headers.get('content-type', '')
                
                if 'application/json' in content_type:
                    data = await response.json()
                    print(f"  ✅ JSON Response: {json.dumps(data, indent=2)}")
                    
                    # Look for success indicators
                    if isinstance(data, dict):
                        if data.get('success') or data.get('status') == 'success':
                            print("  🌟 SUCCESS INDICATOR FOUND!")
                        if 'meetings' in str(data).lower() or 'synced' in str(data).lower():
                            print("  🔥 MEETING SYNC DETECTED!")
                        if data.get('count', 0) > 0 or data.get('processed', 0) > 0:
                            print(f"  📊 PROCESSED COUNT: {data.get('count') or data.get('processed')}")
                else:
                    text = await response.text()
                    print(f"  📄 Text Response: {text[:300]}...")
                    
            else:
                error_text = await response.text()
                print(f"  ❌ Error Response: {error_text[:200]}...")
                
        except Exception as e:
            print(f"  ⚠️ Response processing error: {str(e)}")
    
    def print_final_summary(self, all_results: List[Dict]):
        """Print final summary and recommendations."""
        
        print("\n" + "=" * 80)
        print("🏆 FINAL SUMMARY & RECOMMENDATIONS")
        print("=" * 80)
        
        excellent_workers = []
        good_workers = []
        
        for result in all_results:
            worker_name = result['url'].split('//')[1].split('.')[0]
            
            print(f"\n🔧 {worker_name}:")
            print(f"   URL: {result['url']}")
            print(f"   Capabilities: {', '.join(result['capabilities'])}")
            print(f"   Recommendation: {result['recommendation']}")
            
            if result['recommendation'].startswith('EXCELLENT'):
                excellent_workers.append(result)
            elif result['recommendation'].startswith('GOOD'):
                good_workers.append(result)
        
        print(f"\n🎯 FINAL RECOMMENDATION:")
        print("-" * 30)
        
        if excellent_workers:
            best_worker = excellent_workers[0]
            print(f"✅ USE THIS WORKER: {best_worker['url']}")
            print("   This worker has Fireflies + Supabase integration!")
            print("\n🔧 Next Steps:")
            print("1. Configure environment variables in Cloudflare dashboard")
            print("2. Add Railway vectorization API URL to worker")
            print("3. Test sync manually")
            print("4. Set up cron monitoring")
            
        elif good_workers:
            best_worker = good_workers[0]
            print(f"⚠️ POTENTIALLY USE: {best_worker['url']}")
            print("   This worker has some integration, may need configuration")
            
        else:
            print("❌ NO SUITABLE WORKER FOUND")
            print("   Recommend deploying the new worker from cloudflare-worker/")
        
        # Save detailed results
        with open('/Users/meganharrison/Documents/github/alleato-rag-vectorize/worker_test_results.json', 'w') as f:
            json.dump(self.results, f, indent=2, default=str)
        
        print(f"\n📄 Detailed results saved to: worker_test_results.json")

async def main():
    """Main function."""
    
    print("🚀 COMPREHENSIVE CLOUDFLARE WORKER TESTING")
    print("Testing all 6 workers to find the best one for Fireflies sync...")
    print()
    
    tester = WorkerTester()
    await tester.trigger_all_workers_manual_sync()

if __name__ == "__main__":
    asyncio.run(main())
