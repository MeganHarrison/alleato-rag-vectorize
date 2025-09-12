#!/usr/bin/env python3
"""
URGENT FIX: Process the 356 Pending Meetings
The database shows 356 meetings marked as 'pending' that need vectorization.
"""

import asyncio
import asyncpg
import aiohttp
import os
import json
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

async def process_pending_meetings_urgently():
    """Process the 356 pending meetings immediately."""
    
    print("🚨 URGENT: PROCESSING 356 PENDING MEETINGS")
    print("=" * 60)
    
    database_url = os.getenv('DATABASE_URL')
    railway_api = 'https://alleato-rag-vectorize-production.up.railway.app'
    
    if not database_url:
        print("❌ DATABASE_URL not found")
        return
    
    try:
        # Get pending meetings
        conn = await asyncpg.connect(database_url)
        
        pending_meetings = await conn.fetch("""
            SELECT 
                id,
                title,
                created_at,
                processing_status
            FROM meetings 
            WHERE processing_status = 'pending'
            ORDER BY created_at DESC
            LIMIT 20
        """)
        
        print(f"📋 Found {len(pending_meetings)} pending meetings to process")
        print("Processing first 20 to test the pipeline...")
        
        await conn.close()
        
        if not pending_meetings:
            print("❌ No pending meetings found")
            return
        
        # Test Railway API first
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
            
            print(f"\n🧪 Testing Railway API...")
            try:
                async with session.get(f"{railway_api}/health") as response:
                    if response.status == 200:
                        health_data = await response.json()
                        print("✅ Railway API is responding")
                        print(f"   Database status: {health_data.get('database_status', 'unknown')}")
                        print(f"   Service initialized: {health_data.get('service_initialized', 'unknown')}")
                    else:
                        print(f"⚠️ Railway API health check: {response.status}")
                        error = await response.text()
                        print(f"   Error: {error[:100]}")
                        return
            except Exception as e:
                print(f"❌ Railway API error: {e}")
                return
            
            print(f"\n🔄 Processing pending meetings...")
            
            successful = 0
            failed = 0
            
            for i, meeting in enumerate(pending_meetings, 1):
                meeting_id = str(meeting['id'])
                title = meeting['title'][:50] + "..." if len(meeting['title']) > 50 else meeting['title']
                
                print(f"\n{i}/20: {title}")
                print(f"   ID: {meeting_id}")
                print(f"   Created: {meeting['created_at'].date()}")
                
                try:
                    payload = {
                        'document_id': meeting_id,
                        'document_type': 'meeting',
                        'force_revectorize': False,
                        'use_intelligent_chunking': True
                    }
                    
                    async with session.post(f"{railway_api}/api/vectorize", 
                                          json=payload) as response:
                        
                        if response.status == 200:
                            try:
                                result = await response.json()
                                
                                if result.get('success'):
                                    chunks = result.get('chunks_created', 0)
                                    embeddings = result.get('embeddings_generated', 0)
                                    processing_time = result.get('processing_time_ms', 0)
                                    
                                    print(f"   ✅ SUCCESS: {chunks} chunks, {embeddings} embeddings ({processing_time:.0f}ms)")
                                    successful += 1
                                    
                                    if chunks == 0:
                                        message = result.get('message', '')
                                        print(f"   ℹ️ Note: {message}")
                                else:
                                    error = result.get('error', 'Unknown error')
                                    print(f"   ❌ Failed: {error}")
                                    failed += 1
                                    
                            except json.JSONDecodeError:
                                response_text = await response.text()
                                print(f"   ⚠️ Non-JSON response: {response_text[:100]}")
                                failed += 1
                        else:
                            error_text = await response.text()
                            print(f"   ❌ HTTP {response.status}: {error_text[:100]}")
                            failed += 1
                            
                except Exception as e:
                    print(f"   ❌ Request error: {str(e)[:50]}")
                    failed += 1
                
                # Small delay between requests
                await asyncio.sleep(1)
                
                # Show progress every 5 meetings
                if i % 5 == 0:
                    print(f"\n📊 Progress: {successful} successful, {failed} failed")
            
            print(f"\n" + "=" * 60)
            print(f"🏁 FINAL RESULTS:")
            print(f"   ✅ Successful: {successful}")
            print(f"   ❌ Failed: {failed}")
            print(f"   📈 Success rate: {successful/(successful+failed)*100:.1f}%" if (successful+failed) > 0 else "N/A")
            
            if successful > 0:
                print(f"\n🎉 SUCCESS! The vectorization pipeline is working!")
                print(f"💡 Next steps:")
                print(f"   1. Process remaining {356 - 20} pending meetings")
                print(f"   2. Set up automation to prevent future backlogs")
                print(f"   3. Check database for new embeddings")
            else:
                print(f"\n❌ FAILED! The vectorization pipeline has issues:")
                print(f"   - Check Railway API logs")
                print(f"   - Verify database connection")
                print(f"   - Check environment variables")
        
    except Exception as e:
        print(f"❌ Processing failed: {e}")

async def verify_new_embeddings():
    """Check if new embeddings were created."""
    
    print(f"\n🔍 VERIFICATION: Checking for new embeddings...")
    
    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        return
    
    try:
        conn = await asyncpg.connect(database_url)
        
        # Check for very recent embeddings (last 10 minutes)
        recent_cutoff = datetime.now() - timedelta(minutes=10)
        
        recent_chunks = await conn.fetchval("""
            SELECT COUNT(*) FROM meeting_chunks 
            WHERE created_at > $1
        """, recent_cutoff)
        
        recent_embeddings = await conn.fetchval("""
            SELECT COUNT(*) FROM meeting_embeddings 
            WHERE created_at > $1
        """, recent_cutoff)
        
        print(f"📊 NEW in last 10 minutes:")
        print(f"   Chunks: {recent_chunks}")
        print(f"   Embeddings: {recent_embeddings}")
        
        if recent_chunks > 0 or recent_embeddings > 0:
            print(f"🎉 SUCCESS! New embeddings are being created!")
        else:
            print(f"⚠️ No new embeddings yet (may take time to appear)")
        
        await conn.close()
        
    except Exception as e:
        print(f"❌ Verification error: {e}")

async def main():
    """Main function."""
    await process_pending_meetings_urgently()
    await verify_new_embeddings()

if __name__ == "__main__":
    import asyncio
    from datetime import timedelta
    asyncio.run(main())
