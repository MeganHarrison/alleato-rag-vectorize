#!/usr/bin/env python3
"""
Manually trigger enhanced cross-project intelligence for recent documents
"""

import asyncio
import sys
import os
sys.path.append('/Users/meganharrison/Documents/github/alleato-rag-vectorize')

from enhanced_cross_project_intelligence import EnhancedCrossProjectIntelligence

async def process_recent_documents():
    """Process recent documents with enhanced cross-project intelligence"""
    
    print("🚀 MANUAL ENHANCED CROSS-PROJECT INTELLIGENCE PROCESSING")
    print("=======================================================")
    
    try:
        processor = EnhancedCrossProjectIntelligence()
        
        # Get database connection
        conn = await processor.get_db_connection()
        
        # Get recent documents that need processing
        recent_docs = await conn.fetch("""
            SELECT d.id, d.title, d.created_at, d.processing_status
            FROM documents d
            WHERE d.processing_status = 'completed'
            AND d.content IS NOT NULL
            AND LENGTH(d.content) > 100
            AND d.created_at > NOW() - INTERVAL '7 days'
            ORDER BY d.created_at DESC
            LIMIT 10
        """)
        
        print(f"📄 Found {len(recent_docs)} recent documents to process")
        
        total_insights = 0
        
        for doc in recent_docs:
            print(f"\n🔄 Processing: {doc['title']}")
            try:
                insights = await processor.process_document(str(doc['id']))
                insight_count = len(insights)
                total_insights += insight_count
                
                # Count related projects and initiatives
                project_count = sum(len(i.related_projects) for i in insights)
                initiative_count = sum(len(i.related_initiatives) for i in insights)
                
                print(f"✅ Extracted {insight_count} insights")
                print(f"   - {project_count} project connections")
                print(f"   - {initiative_count} initiative connections")
                
            except Exception as e:
                print(f"❌ Error processing {doc['title']}: {e}")
                continue
        
        await conn.close()
        
        print(f"\n🎯 PROCESSING COMPLETE")
        print(f"📊 Total insights generated: {total_insights}")
        print(f"📄 Documents processed: {len(recent_docs)}")
        
        if total_insights > 0:
            print("\n✅ SUCCESS: Enhanced cross-project intelligence is working!")
            print("Check your Supabase tables:")
            print("   - project_insights: For client project insights")
            print("   - initiative_insights: For internal initiative insights")
        else:
            print("\n⚠️  No insights generated - check:")
            print("   - Document content quality")
            print("   - OpenAI API key")
            print("   - Project/initiative data in database")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    asyncio.run(process_recent_documents())
