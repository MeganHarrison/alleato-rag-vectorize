#!/usr/bin/env python3
"""
Quick check and manual processing for missing insights
"""

import asyncio
import os
from datetime import datetime, timedelta

# Simple check to see what's in the database
async def check_insight_status():
    """Check current insight generation status"""
    
    print("🔍 INSIGHTS STATUS CHECK")
    print("=======================")
    print(f"📅 Checking since 9/9 (your last insights date)")
    
    # Check if we can connect to database
    DATABASE_URL = os.getenv('DATABASE_URL')
    if not DATABASE_URL:
        print("❌ DATABASE_URL not found in environment")
        print("Set it with: export DATABASE_URL='your-supabase-connection-string'")
        return
    
    try:
        import asyncpg
        conn = await asyncpg.connect(DATABASE_URL)
        
        # Check recent documents
        recent_docs = await conn.fetch("""
            SELECT d.id, d.title, d.created_at, d.processing_status,
                   pi.id IS NOT NULL as has_project_insights,
                   ii.id IS NOT NULL as has_initiative_insights
            FROM documents d
            LEFT JOIN project_insights pi ON pi.meeting_id = d.id::text
            LEFT JOIN initiative_insights ii ON ii.document_id = d.id
            WHERE d.created_at > '2024-09-09'
            ORDER BY d.created_at DESC
            LIMIT 20
        """)
        
        print(f"\n📄 Found {len(recent_docs)} documents since 9/9:")
        print("-" * 80)
        
        vectorized_count = 0
        insight_count = 0
        
        for doc in recent_docs:
            status = "✅" if doc['processing_status'] == 'completed' else "❌"
            insights = "✅" if (doc['has_project_insights'] or doc['has_initiative_insights']) else "❌"
            
            if doc['processing_status'] == 'completed':
                vectorized_count += 1
            if doc['has_project_insights'] or doc['has_initiative_insights']:
                insight_count += 1
            
            print(f"{status} {insights} | {doc['created_at'].strftime('%m/%d')} | {doc['title'][:50]}")
        
        print("-" * 80)
        print(f"📊 Summary:")
        print(f"   📄 Total documents: {len(recent_docs)}")
        print(f"   ✅ Vectorized: {vectorized_count}")
        print(f"   💡 With insights: {insight_count}")
        print(f"   🚨 Missing insights: {vectorized_count - insight_count}")
        
        if vectorized_count > insight_count:
            print(f"\n⚠️  GAP IDENTIFIED: {vectorized_count - insight_count} vectorized documents have no insights!")
            print("This confirms the insight generation service is not running.")
        
        await conn.close()
        
        # Check if manual processing script worked
        manual_insights = await asyncpg.connect(DATABASE_URL)
        recent_manual = await manual_insights.fetch("""
            SELECT COUNT(*) as count FROM project_insights 
            WHERE created_at > NOW() - INTERVAL '2 hours'
        """)
        await manual_insights.close()
        
        manual_count = recent_manual[0]['count'] if recent_manual else 0
        if manual_count > 0:
            print(f"\n🎉 GOOD NEWS: {manual_count} insights generated in last 2 hours (manual processing worked!)")
        else:
            print(f"\n❌ Manual processing didn't generate insights - check script errors")
        
    except Exception as e:
        print(f"❌ Database connection error: {e}")

if __name__ == "__main__":
    asyncio.run(check_insight_status())
