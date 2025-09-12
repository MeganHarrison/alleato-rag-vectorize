#!/usr/bin/env python3
"""
Supabase Meeting Checker
Checks for new meetings added to Supabase after worker testing.
"""

import asyncio
import asyncpg
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

async def check_recent_meetings():
    """Check for meetings added in the last hour."""
    
    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        print("❌ DATABASE_URL not found in environment")
        return
    
    try:
        print("🔍 CHECKING SUPABASE FOR NEW MEETINGS")
        print("=" * 50)
        
        conn = await asyncpg.connect(database_url)
        
        # Check total meetings
        total_meetings = await conn.fetchval("SELECT COUNT(*) FROM meetings")
        print(f"📊 Total meetings in database: {total_meetings}")
        
        # Check recent meetings (last hour)
        recent_cutoff = datetime.now() - timedelta(hours=1)
        recent_meetings = await conn.fetch("""
            SELECT 
                id,
                title,
                fireflies_id,
                created_at,
                source,
                processing_status
            FROM meetings 
            WHERE created_at > $1
            ORDER BY created_at DESC
        """, recent_cutoff)
        
        if recent_meetings:
            print(f"\n🆕 NEW MEETINGS (last hour): {len(recent_meetings)}")
            for meeting in recent_meetings:
                print(f"  • {meeting['title']}")
                print(f"    ID: {meeting['id']}")
                print(f"    Fireflies ID: {meeting['fireflies_id']}")
                print(f"    Created: {meeting['created_at']}")
                print(f"    Source: {meeting['source']}")
                print(f"    Status: {meeting['processing_status']}")
                print()
        else:
            print("\n❌ NO NEW MEETINGS in the last hour")
        
        # Check latest meeting overall
        latest_meeting = await conn.fetchrow("""
            SELECT title, created_at, source, fireflies_id
            FROM meetings 
            ORDER BY created_at DESC 
            LIMIT 1
        """)
        
        if latest_meeting:
            print(f"📅 LATEST MEETING:")
            print(f"   Title: {latest_meeting['title']}")
            print(f"   Created: {latest_meeting['created_at']}")
            print(f"   Source: {latest_meeting['source']}")
            print(f"   Fireflies ID: {latest_meeting['fireflies_id']}")
        
        # Check meetings by source
        source_counts = await conn.fetch("""
            SELECT source, COUNT(*) as count
            FROM meetings 
            GROUP BY source
            ORDER BY count DESC
        """)
        
        print(f"\n📊 MEETINGS BY SOURCE:")
        for row in source_counts:
            print(f"   {row['source'] or 'NULL'}: {row['count']}")
        
        await conn.close()
        
    except Exception as e:
        print(f"❌ Database error: {e}")

async def check_meeting_content_quality():
    """Check the quality of meeting content in database."""
    
    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        return
    
    try:
        conn = await asyncpg.connect(database_url)
        
        print(f"\n🔍 CONTENT QUALITY CHECK:")
        print("-" * 30)
        
        # Check for meetings with actual content
        content_stats = await conn.fetchrow("""
            SELECT 
                COUNT(*) as total,
                COUNT(CASE WHEN content IS NOT NULL AND LENGTH(content) > 100 THEN 1 END) as with_content,
                COUNT(CASE WHEN transcript_url IS NOT NULL THEN 1 END) as with_transcript_url,
                COUNT(CASE WHEN participants IS NOT NULL THEN 1 END) as with_participants
            FROM meetings
        """)
        
        print(f"📊 Content Statistics:")
        print(f"   Total meetings: {content_stats['total']}")
        print(f"   With content (>100 chars): {content_stats['with_content']}")
        print(f"   With transcript URL: {content_stats['with_transcript_url']}")
        print(f"   With participants: {content_stats['with_participants']}")
        
        # Sample recent meeting content
        sample_meeting = await conn.fetchrow("""
            SELECT title, content, participants, metadata
            FROM meetings 
            WHERE content IS NOT NULL 
            ORDER BY created_at DESC 
            LIMIT 1
        """)
        
        if sample_meeting:
            print(f"\n📝 SAMPLE RECENT MEETING:")
            print(f"   Title: {sample_meeting['title']}")
            print(f"   Content length: {len(sample_meeting['content'] or '')}")
            print(f"   Has participants: {bool(sample_meeting['participants'])}")
            print(f"   Content preview: {(sample_meeting['content'] or '')[:150]}...")
        
        await conn.close()
        
    except Exception as e:
        print(f"❌ Content check error: {e}")

async def main():
    """Main function."""
    await check_recent_meetings()
    await check_meeting_content_quality()
    
    print(f"\n🎯 INTERPRETATION:")
    print("✅ If you see new meetings with recent timestamps → Worker is working!")
    print("⚠️ If meetings have no content → Worker needs content fetching")
    print("❌ If no new meetings → Worker may not be saving to Supabase")

if __name__ == "__main__":
    asyncio.run(main())
