#!/usr/bin/env python3
"""
Coordinated Worker Testing and Supabase Verification
Tests all workers and immediately checks Supabase for results.
"""

import asyncio
import aiohttp
import asyncpg
import os
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

class CoordinatedTester:
    """Coordinates worker testing with Supabase verification."""
    
    def __init__(self):
        self.workers = [
            'https://fireflies-ingest-worker.megan-d14.workers.dev',
            'https://rag-fireflies-ingest-worker.megan-d14.workers.dev',
            'https://worker-alleato-fireflies-supabase-rag.megan-d14.workers.dev',
            'https://worker-alleato-fireflies-rag.megan-d14.workers.dev',
            'https://fireflies-rag-ingest-v2-production.megan-d14.workers.dev',
            'https://fireflies-rag-worker.megan-d14.workers.dev'
        ]
        self.database_url = os.getenv('DATABASE_URL')
        self.test_results = []
    
    async def test_worker_with_verification(self, worker_url: str):
        """Test a worker and immediately verify Supabase changes."""
        
        worker_name = worker_url.split('//')[1].split('.')[0]
        print(f"\n🧪 TESTING: {worker_name}")
        print("=" * 60)
        
        # Get baseline meeting count
        initial_count = await self.get_meeting_count()
        initial_time = datetime.now()
        
        # Test the worker
        worker_result = await self.trigger_worker_sync(worker_url)
        
        # Wait a moment for processing
        await asyncio.sleep(3)
        
        # Check for new meetings
        final_count = await self.get_meeting_count()
        new_meetings = await self.get_meetings_after_time(initial_time)
        
        result = {
            'worker_name': worker_name,
            'worker_url': worker_url,
            'initial_count': initial_count,
            'final_count': final_count,
            'meetings_added': final_count - initial_count,
            'new_meetings': new_meetings,
            'worker_response': worker_result,
            'success': final_count > initial_count
        }
        
        self.test_results.append(result)
        
        # Report results
        print(f"📊 RESULTS for {worker_name}:")
        print(f"   Meetings before: {initial_count}")
        print(f"   Meetings after: {final_count}")
        print(f"   New meetings: {final_count - initial_count}")
        
        if result['success']:
            print(f"   ✅ SUCCESS! This worker added {len(new_meetings)} meetings to Supabase")
            for meeting in new_meetings:
                print(f"      • {meeting['title']} (ID: {meeting['id']})")
        else:
            print(f"   ❌ No new meetings added to Supabase")
        
        return result
    
    async def trigger_worker_sync(self, worker_url: str):
        """Trigger sync on a worker."""
        
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            
            # Try different sync approaches
            approaches = [
                ('POST', '/sync', {}),
                ('GET', '/sync', None),
                ('POST', '/trigger', {}),
                ('POST', '/fireflies', {}),
                ('POST', '/ingest', {})
            ]
            
            for method, endpoint, payload in approaches:
                try:
                    test_url = f"{worker_url}{endpoint}"
                    
                    if method == 'POST':
                        async with session.post(test_url, json=payload) as response:
                            if response.status == 200:
                                data = await response.json()
                                print(f"   ✅ {method} {endpoint}: Success")
                                return {'status': 200, 'data': data, 'endpoint': endpoint}
                    else:
                        async with session.get(test_url) as response:
                            if response.status == 200:
                                data = await response.json()
                                print(f"   ✅ {method} {endpoint}: Success")
                                return {'status': 200, 'data': data, 'endpoint': endpoint}
                                
                except Exception as e:
                    continue  # Try next approach
            
            print(f"   ❌ No working sync endpoints found")
            return {'status': 'failed', 'error': 'No working endpoints'}
    
    async def get_meeting_count(self):
        """Get current meeting count from Supabase."""
        if not self.database_url:
            return 0
        
        try:
            conn = await asyncpg.connect(self.database_url)
            count = await conn.fetchval("SELECT COUNT(*) FROM meetings")
            await conn.close()
            return count
        except:
            return 0
    
    async def get_meetings_after_time(self, cutoff_time: datetime):
        """Get meetings created after a specific time."""
        if not self.database_url:
            return []
        
        try:
            conn = await asyncpg.connect(self.database_url)
            meetings = await conn.fetch("""
                SELECT id, title, fireflies_id, created_at, source
                FROM meetings 
                WHERE created_at > $1
                ORDER BY created_at DESC
            """, cutoff_time)
            await conn.close()
            return [dict(meeting) for meeting in meetings]
        except:
            return []
    
    async def run_coordinated_test(self):
        """Run the coordinated test on all workers."""
        
        print("🚀 COORDINATED WORKER TESTING")
        print("Testing each worker and immediately checking Supabase...")
        print("=" * 80)
        
        for worker_url in self.workers:
            await self.test_worker_with_verification(worker_url)
            # Small delay between tests
            await asyncio.sleep(2)
        
        # Final summary
        await self.print_final_summary()
    
    async def print_final_summary(self):
        """Print final summary of all tests."""
        
        print("\n" + "=" * 80)
        print("🏆 FINAL COORDINATED TEST RESULTS")
        print("=" * 80)
        
        successful_workers = [r for r in self.test_results if r['success']]
        
        if successful_workers:
            print(f"\n✅ WORKING WORKERS ({len(successful_workers)}):")
            for result in successful_workers:
                print(f"   🌟 {result['worker_name']}")
                print(f"      URL: {result['worker_url']}")
                print(f"      Added {result['meetings_added']} meetings")
                print(f"      New meetings: {[m['title'] for m in result['new_meetings']]}")
                print()
            
            # Recommend best worker
            best_worker = max(successful_workers, key=lambda x: x['meetings_added'])
            print(f"🎯 RECOMMENDED WORKER:")
            print(f"   ✅ USE: {best_worker['worker_name']}")
            print(f"   URL: {best_worker['worker_url']}")
            print(f"   Reason: Added {best_worker['meetings_added']} meetings successfully")
            
            print(f"\n🔧 NEXT STEPS:")
            print("1. Configure this worker with Railway vectorization API URL")
            print("2. Set up cron job for automatic hourly sync")
            print("3. Test the full pipeline: Sync → Vectorization")
            
        else:
            print("❌ NO WORKING WORKERS FOUND")
            print("All workers failed to add meetings to Supabase")
            print("\n💡 ALTERNATIVES:")
            print("1. Deploy new worker from cloudflare-worker/ directory")
            print("2. Check worker environment variables in Cloudflare dashboard")
            print("3. Use Railway API with manual triggers")
        
        # Save results
        with open('/Users/meganharrison/Documents/github/alleato-rag-vectorize/coordinated_test_results.json', 'w') as f:
            json.dump(self.test_results, f, indent=2, default=str)
        
        print(f"\n📄 Detailed results saved to: coordinated_test_results.json")

async def main():
    """Main function."""
    tester = CoordinatedTester()
    await tester.run_coordinated_test()

if __name__ == "__main__":
    asyncio.run(main())
