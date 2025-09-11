#!/usr/bin/env python3
"""
Vectorization Gap Analysis and Fix
Identifies meetings in Supabase that need vectorization and processes them.
"""

import asyncio
import asyncpg
import aiohttp
import os
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

class VectorizationGapFixer:
    """Finds and fixes the vectorization gap."""
    
    def __init__(self):
        self.database_url = os.getenv('DATABASE_URL')
        self.railway_api = 'https://alleato-rag-vectorize-production.up.railway.app'
        
    async def analyze_vectorization_gap(self):
        """Analyze what meetings exist vs what's been vectorized."""
        
        print("🔍 VECTORIZATION GAP ANALYSIS")
        print("=" * 60)
        
        if not self.database_url:
            print("❌ DATABASE_URL not found")
            return
        
        try:
            conn = await asyncpg.connect(self.database_url)
            
            # Check total meetings
            total_meetings = await conn.fetchval("SELECT COUNT(*) FROM meetings")
            print(f"📊 Total meetings in database: {total_meetings}")
            
            # Check meetings since 9/9
            cutoff_date = datetime(2024, 9, 9)  # 9/9 when embeddings stopped
            recent_meetings = await conn.fetch("""
                SELECT 
                    id,
                    title,
                    created_at,
                    processing_status,
                    fireflies_id
                FROM meetings 
                WHERE created_at > $1
                ORDER BY created_at DESC
            """, cutoff_date)
            
            print(f"📅 Meetings since 9/9/2024: {len(recent_meetings)}")
            
            if recent_meetings:
                print("\nRecent meetings:")
                for meeting in recent_meetings[:5]:  # Show first 5
                    print(f"  • {meeting['title']} ({meeting['created_at'].date()})")
                    print(f"    Status: {meeting['processing_status']}")
                    print(f"    ID: {meeting['id']}")
                if len(recent_meetings) > 5:
                    print(f"  ... and {len(recent_meetings) - 5} more")
            
            # Check vectorization status
            print(f"\n🧮 VECTORIZATION STATUS:")
            
            # Check if we have chunks/embeddings tables
            tables_exist = await conn.fetch("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name IN ('chunks', 'meeting_chunks', 'embeddings', 'meeting_embeddings')
            """)
            
            print(f"📋 Vectorization tables found: {[t['table_name'] for t in tables_exist]}")
            
            # Check for chunks
            for table_row in tables_exist:
                table_name = table_row['table_name']
                if 'chunk' in table_name:
                    try:
                        chunk_count = await conn.fetchval(f"SELECT COUNT(*) FROM {table_name}")
                        print(f"   {table_name}: {chunk_count} entries")
                        
                        if chunk_count > 0:
                            latest_chunk = await conn.fetchval(f"SELECT MAX(created_at) FROM {table_name}")
                            print(f"   Latest chunk: {latest_chunk}")
                    except Exception as e:
                        print(f"   {table_name}: Error - {str(e)[:50]}")
            
            # Check for embeddings
            for table_row in tables_exist:
                table_name = table_row['table_name']
                if 'embedding' in table_name:
                    try:
                        embedding_count = await conn.fetchval(f"SELECT COUNT(*) FROM {table_name}")
                        print(f"   {table_name}: {embedding_count} entries")
                        
                        if embedding_count > 0:
                            latest_embedding = await conn.fetchval(f"SELECT MAX(created_at) FROM {table_name}")
                            print(f"   Latest embedding: {latest_embedding}")
                    except Exception as e:
                        print(f"   {table_name}: Error - {str(e)[:50]}")
            
            # Find meetings that need vectorization
            unprocessed_meetings = await conn.fetch("""
                SELECT 
                    id,
                    title,
                    created_at,
                    processing_status
                FROM meetings 
                WHERE (processing_status IS NULL OR processing_status = 'pending')
                AND created_at > $1
                ORDER BY created_at DESC
                LIMIT 20
            """, cutoff_date)
            
            print(f"\n🔄 MEETINGS NEEDING VECTORIZATION: {len(unprocessed_meetings)}")
            
            await conn.close()
            return unprocessed_meetings, recent_meetings
            
        except Exception as e:
            print(f"❌ Database analysis error: {e}")
            return [], []
    
    async def test_railway_api(self):
        """Test if Railway vectorization API is working."""
        
        print(f"\n🚂 TESTING RAILWAY API: {self.railway_api}")
        print("-" * 40)
        
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            
            # Test health
            try:
                async with session.get(f"{self.railway_api}/health") as response:
                    if response.status == 200:
                        data = await response.json()
                        print("✅ Railway API is healthy")
                        print(f"   Response: {json.dumps(data, indent=2)}")
                        return True
                    else:
                        print(f"⚠️ Railway API health: {response.status}")
                        error = await response.text()
                        print(f"   Error: {error[:100]}")
                        return False
            except Exception as e:
                print(f"❌ Railway API error: {e}")
                return False
    
    async def trigger_vectorization_for_meetings(self, meetings):
        """Trigger vectorization for specific meetings."""
        
        if not meetings:
            print("ℹ️ No meetings to vectorize")
            return
        
        print(f"\n🔄 TRIGGERING VECTORIZATION FOR {len(meetings)} MEETINGS")
        print("-" * 60)
        
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
            
            successful = 0
            failed = 0
            
            for meeting in meetings:
                meeting_id = str(meeting['id'])
                title = meeting['title']
                
                print(f"\n📝 Processing: {title}")
                print(f"   ID: {meeting_id}")
                
                try:
                    payload = {
                        'document_id': meeting_id,
                        'document_type': 'meeting',
                        'force_revectorize': False,
                        'use_intelligent_chunking': True
                    }
                    
                    async with session.post(f"{self.railway_api}/api/vectorize", 
                                          json=payload) as response:
                        
                        if response.status == 200:
                            result = await response.json()
                            if result.get('success'):
                                chunks = result.get('chunks_created', 0)
                                embeddings = result.get('embeddings_generated', 0)
                                print(f"   ✅ Success: {chunks} chunks, {embeddings} embeddings")
                                successful += 1
                            else:
                                print(f"   ⚠️ API returned success=false: {result.get('error', 'Unknown error')}")
                                failed += 1
                        else:
                            error = await response.text()
                            print(f"   ❌ Failed ({response.status}): {error[:100]}")
                            failed += 1
                            
                except Exception as e:
                    print(f"   ❌ Error: {str(e)[:50]}")
                    failed += 1
                
                # Small delay between requests
                await asyncio.sleep(1)
            
            print(f"\n📊 VECTORIZATION RESULTS:")
            print(f"   ✅ Successful: {successful}")
            print(f"   ❌ Failed: {failed}")
            print(f"   📈 Success rate: {successful/(successful+failed)*100:.1f}%" if (successful+failed) > 0 else "N/A")
    
    async def run_complete_fix(self):
        """Run the complete vectorization gap fix."""
        
        print("🚀 VECTORIZATION GAP FIX")
        print("Analyzing and fixing the missing embeddings issue...")
        print()
        
        # Step 1: Analyze the gap
        unprocessed, recent = await self.analyze_vectorization_gap()
        
        # Step 2: Test Railway API
        api_working = await self.test_railway_api()
        
        if not api_working:
            print("❌ Cannot proceed - Railway API is not accessible")
            return
        
        # Step 3: Process unprocessed meetings first
        if unprocessed:
            print(f"\n🎯 PRIORITY: Processing {len(unprocessed)} unprocessed meetings")
            await self.trigger_vectorization_for_meetings(unprocessed)
        
        # Step 4: Process recent meetings if needed
        if not unprocessed and recent:
            print(f"\n🔄 Processing {min(10, len(recent))} recent meetings (in case they need re-processing)")
            await self.trigger_vectorization_for_meetings(recent[:10])
        
        # Step 5: Final verification
        await self.verify_vectorization_success()
    
    async def verify_vectorization_success(self):
        """Verify that vectorization was successful."""
        
        print(f"\n🔍 VERIFICATION: Checking for new embeddings...")
        
        if not self.database_url:
            print("❌ Cannot verify - no database access")
            return
        
        try:
            conn = await asyncpg.connect(self.database_url)
            
            # Check for recent chunks/embeddings
            cutoff = datetime.now() - timedelta(minutes=10)
            
            tables_to_check = ['chunks', 'meeting_chunks', 'embeddings', 'meeting_embeddings']
            
            for table_name in tables_to_check:
                try:
                    recent_count = await conn.fetchval(f"""
                        SELECT COUNT(*) FROM {table_name} 
                        WHERE created_at > $1
                    """, cutoff)
                    
                    if recent_count > 0:
                        print(f"✅ {table_name}: {recent_count} new entries in last 10 minutes")
                    else:
                        print(f"ℹ️ {table_name}: No new entries")
                        
                except Exception as e:
                    print(f"ℹ️ {table_name}: Table not found or error")
            
            await conn.close()
            
        except Exception as e:
            print(f"❌ Verification error: {e}")

async def main():
    """Main function."""
    fixer = VectorizationGapFixer()
    await fixer.run_complete_fix()

if __name__ == "__main__":
    asyncio.run(main())
