#!/usr/bin/env python3
"""
Standalone Insights Service for Railway Deployment
This creates insights for all documents that have been vectorized but lack insights
"""

import asyncio
import os
import sys
from datetime import datetime
import asyncpg
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add the parent directory to sys.path so we can import our enhanced system
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

async def run_insights_service():
    """Main insights service that runs continuously"""
    
    logger.info("🚀 STARTING STANDALONE INSIGHTS SERVICE")
    logger.info("====================================")
    
    DATABASE_URL = os.getenv('DATABASE_URL')
    if not DATABASE_URL:
        logger.error("DATABASE_URL environment variable not set")
        return
    
    try:
        # Import our enhanced cross-project intelligence
        from enhanced_cross_project_intelligence import EnhancedCrossProjectIntelligence
        
        processor = EnhancedCrossProjectIntelligence()
        
        while True:
            try:
                logger.info("🔄 Checking for documents needing insights...")
                
                # Get database connection
                conn = await asyncpg.connect(DATABASE_URL)
                
                # Find documents that are vectorized but have no insights
                pending_docs = await conn.fetch("""
                    SELECT d.id, d.title, d.created_at, d.processing_status
                    FROM documents d
                    LEFT JOIN project_insights pi ON pi.meeting_id = d.id::text
                    LEFT JOIN initiative_insights ii ON ii.document_id = d.id
                    WHERE d.processing_status = 'completed'
                    AND d.content IS NOT NULL
                    AND LENGTH(d.content) > 100
                    AND pi.id IS NULL
                    AND ii.id IS NULL
                    AND d.created_at > NOW() - INTERVAL '30 days'
                    ORDER BY d.created_at DESC
                    LIMIT 10
                """)
                
                if pending_docs:
                    logger.info(f"📄 Found {len(pending_docs)} documents needing insights")
                    
                    for doc in pending_docs:
                        try:
                            logger.info(f"🔄 Processing: {doc['title']}")
                            
                            # Process with enhanced cross-project intelligence
                            insights = await processor.process_document(str(doc['id']))
                            
                            # Count results
                            project_connections = sum(len(i.related_projects) for i in insights)
                            initiative_connections = sum(len(i.related_initiatives) for i in insights)
                            
                            logger.info(f"✅ Generated {len(insights)} insights")
                            logger.info(f"   - {project_connections} project connections")
                            logger.info(f"   - {initiative_connections} initiative connections")
                            
                        except Exception as e:
                            logger.error(f"❌ Failed to process {doc['title']}: {e}")
                            continue
                else:
                    logger.info("✅ No documents pending insights processing")
                
                await conn.close()
                
                # Wait 5 minutes before next check
                logger.info("😴 Waiting 5 minutes before next check...")
                await asyncio.sleep(300)  # 5 minutes
                
            except Exception as e:
                logger.error(f"❌ Error in insights service loop: {e}")
                await asyncio.sleep(60)  # Wait 1 minute before retry
                
    except Exception as e:
        logger.error(f"❌ Fatal error in insights service: {e}")
        raise

if __name__ == "__main__":
    try:
        asyncio.run(run_insights_service())
    except KeyboardInterrupt:
        logger.info("🛑 Insights service stopped by user")
    except Exception as e:
        logger.error(f"💥 Insights service crashed: {e}")
        sys.exit(1)
