#!/usr/bin/env python3
"""
Quick status check for insights generation
"""

import asyncio
import os
import asyncpg
from datetime import datetime, timedelta

async def check_insights_status():
    """Check if insights were generated recently"""
    
    print("📊 INSIGHTS STATUS CHECK")
    print("========================")
    
    DATABASE_URL = os.getenv('DATABASE_URL')
    if not DATABASE_URL:
        print("❌ Set DATABASE_URL environment variable first")
        return
    
    try:
        conn = await asyncpg.connect(DATABASE_URL)
        
        # Check recent insights
        recent_project_insights = await conn.fetchval("""
            SELECT COUNT(*) FROM project_insights 
            WHERE created_at > NOW() - INTERVAL '2 hours'
        """)
        
        recent_initiative_insights = await conn.fetchval("""
            SELECT COUNT(*) FROM initiative_insights 
            WHERE created_at > NOW() - INTERVAL '2 hours'
        """)
        
        print(f"🔍 New insights in last 2 hours:")
        print(f"   📋 Project insights: {recent_project_insights}")
        print(f"   🎯 Initiative insights: {recent_initiative_insights}")
        
        if recent_project_insights > 0 or recent_initiative_insights > 0:
            print("🎉 SUCCESS: GitHub Action or manual processing worked!")
        else:
            print("⏳ No new insights yet - check if GitHub Action is still running")
        
        # Check documents without insights
        docs_without_insights = await conn.fetchval("""
            SELECT COUNT(*)
            FROM documents d
            LEFT JOIN project_insights pi ON pi.meeting_id = d.id::text
            LEFT JOIN initiative_insights ii ON ii.document_id = d.id
            WHERE d.processing_status = 'completed'
            AND d.content IS NOT NULL
            AND LENGTH(d.content) > 100
            AND pi.id IS NULL
            AND ii.id IS NULL
            AND d.created_at > '2024-09-09'
        """)
        
        print(f"📄 Documents still needing insights: {docs_without_insights}")
        
        # Show recent documents and their status
        recent_docs = await conn.fetch("""
            SELECT d.title, d.created_at::date as date,
                   pi.id IS NOT NULL as has_project_insights,
                   ii.id IS NOT NULL as has_initiative_insights
            FROM documents d
            LEFT JOIN project_insights pi ON pi.meeting_id = d.id::text
            LEFT JOIN initiative_insights ii ON ii.document_id = d.id
            WHERE d.created_at > '2024-09-09'
            ORDER BY d.created_at DESC
            LIMIT 10
        """)
        
        print(f"\n📋 Recent Documents Status:")
        print("-" * 80)
        for doc in recent_docs:
            pi_status = "✅" if doc['has_project_insights'] else "❌"
            ii_status = "✅" if doc['has_initiative_insights'] else "❌"
            print(f"{pi_status}{ii_status} | {doc['date']} | {doc['title'][:50]}")
        
        await conn.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    asyncio.run(check_insights_status())
