#!/usr/bin/env python3
"""
IMMEDIATE VECTORIZATION FIX
Process the meetings that exist but haven't been vectorized since 9/9.
"""

import asyncio
import asyncpg
import aiohttp
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

async def immediate_vectorization_fix():
    """Immediately fix the vectorization gap."""
    
    print("🚨 IMMEDIATE VECTORIZATION FIX")
    print("Processing meetings that exist but haven't been vectorized...")
    print("=" * 60)
    
    database_url = os.getenv('DATABASE_URL')
    railway_api = 'https://alleato-rag-vectorize-production.up.railway.app'
    
    if not database_url:
        print("❌ DATABASE_URL not found")
        return
    
    try:
        # Get meetings that need processing
        conn = await asyncpg.connect(database_url)
        
        # Find recent meetings that might not be vectorized
        cutoff_date = datetime(2024, 9, 9)  # Since 9/9 when embeddings stopped
        
        meetings_to_process = await conn.fetch("""
            SELECT 
                id,
                title,
                created_at,
                processing_status
            FROM meetings 
            WHERE created_at > $1
            AND (processing_status IS NULL OR processing_status IN ('pending', 'failed'))
            ORDER BY created_at DESC
            LIMIT 10
        """, cutoff_date)
        
        print(f"📋 Found {len(meetings_to_process)} meetings to vectorize")
        
        if not meetings_to_process:
            print("ℹ️ No meetings found that need vectorization")
            print("💡 This might mean:")
            print("   - All meetings are already processed")
            print("   - The processing_status field isn't being used")
            print("   - Need to check a different criteria")
            
            # Try getting ANY recent meetings to test
            any_recent = await conn.fetch("""
                SELECT id, title, created_at
                FROM meetings 
                WHERE created_at > $1
                ORDER BY created_at DESC
                LIMIT 5
            """, cutoff_date)
            
            if any_recent:
                print(f"\n🧪 Testing vectorization on {len(any_recent)} recent meetings...")
                meetings_to_process = any_recent
        
        await conn.close()
        
        if not meetings_to_process:
            print("❌ No meetings available for testing")
            return
        
        # Test Railway API and process meetings
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
            
            # Quick Railway API health check
            try:
                async with session.get(f"{railway_api}/health") as response:
                    if response.status == 200:
                        print("✅ Railway API is accessible")
                    else:
                        print(f"⚠️ Railway API health check: {response.status}")
            except Exception as e:
                print(f"❌ Railway API error: {e}")
                return
            
            print(f"\n🔄 Processing {len(meetings_to_process)} meetings...")
            
            for i, meeting in enumerate(meetings_to_process, 1):
                meeting_id = str(meeting['id'])
                title = meeting['title']
                
                print(f"\n{i}. Processing: {title}")
                print(f"   ID: {meeting_id}")
                print(f"   Date: {meeting['created_at'].date()}")
                
                try:
                    payload = {
                        'document_id': meeting_id,
                        'document_type': 'meeting',
                        'force_revectorize': False,  # Don't overwrite existing
                        'use_intelligent_chunking': True
                    }
                    
                    async with session.post(f"{railway_api}/api/vectorize", 
                                          json=payload) as response:
                        
                        response_text = await response.text()
                        
                        if response.status == 200:
                            try:
                                result = await response.json() if 'application/json' in response.headers.get('content-type', '') else {'message': response_text}
                                
                                if isinstance(result, dict) and result.get('success'):
                                    chunks = result.get('chunks_created', 0)
                                    embeddings = result.get('embeddings_generated', 0)
                                    print(f"   ✅ Success: {chunks} chunks, {embeddings} embeddings")
                                    
                                    if chunks == 0 and embeddings == 0:
                                        message = result.get('message', '')
                                        if 'already vectorized' in message.lower():
                                            print(f"   ℹ️ Already vectorized: {message}")
                                        else:
                                            print(f"   ⚠️ No chunks created: {message}")
                                else:
                                    print(f"   ⚠️ Unexpected response: {result}")
                            except:
                                print(f"   ✅ Response: {response_text[:100]}...")
                        else:
                            print(f"   ❌ Failed ({response.status}): {response_text[:100]}")
                            
                except Exception as e:
                    print(f"   ❌ Error: {str(e)[:50]}")
                
                # Delay between requests
                await asyncio.sleep(2)
        
        print(f"\n🎯 COMPLETED!")
        print("Check your database for new embeddings/chunks")
        print("If successful, set up automation to prevent future gaps")
        
    except Exception as e:
        print(f"❌ Fix failed: {e}")

if __name__ == "__main__":
    asyncio.run(immediate_vectorization_fix())
