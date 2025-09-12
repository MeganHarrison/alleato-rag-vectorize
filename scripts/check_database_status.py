#!/usr/bin/env python3
"""
Database Status Checker
Connects directly to the database to check for existing embeddings and potential duplicates.
"""

import asyncio
import asyncpg
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

async def check_database_status():
    """Check the current state of embeddings in the database."""
    
    database_url = os.getenv('DATABASE_URL') or os.getenv('SUPABASE_URL')
    if not database_url:
        print("❌ No DATABASE_URL or SUPABASE_URL found in environment")
        print("💡 You can set this in a .env file or environment variable")
        return
    
    # Convert Supabase URL to direct PostgreSQL URL if needed
    if 'supabase.co' in database_url and not database_url.startswith('postgresql://'):
        print("⚠️ Supabase URL detected - you may need the direct PostgreSQL connection string")
        print("💡 Check your Supabase project settings for the direct connection URL")
        return
    
    try:
        print("🔌 Connecting to database...")
        conn = await asyncpg.connect(database_url)
        
        # Check meetings table
        print("\n📊 MEETINGS ANALYSIS:")
        print("=" * 30)
        
        # Recent meetings count
        recent_meetings = await conn.fetchval("""
            SELECT COUNT(*) FROM meetings 
            WHERE created_at > NOW() - INTERVAL '30 days'
        """)
        print(f"📅 Recent meetings (30 days): {recent_meetings}")
        
        # Processing status breakdown
        status_breakdown = await conn.fetch("""
            SELECT processing_status, COUNT(*) as count
            FROM meetings 
            GROUP BY processing_status
            ORDER BY count DESC
        """)
        
        print("\n📈 Processing Status Breakdown:")
        for row in status_breakdown:
            print(f"   {row['processing_status'] or 'NULL'}: {row['count']}")
        
        # Check chunks table
        print("\n📊 CHUNKS ANALYSIS:")
        print("=" * 30)
        
        total_chunks = await conn.fetchval("SELECT COUNT(*) FROM meeting_chunks")
        print(f"📦 Total chunks: {total_chunks}")
        
        recent_chunks = await conn.fetchval("""
            SELECT COUNT(*) FROM meeting_chunks 
            WHERE created_at > NOW() - INTERVAL '30 days'
        """)
        print(f"📅 Recent chunks (30 days): {recent_chunks}")
        
        latest_chunk = await conn.fetchval("""
            SELECT MAX(created_at) FROM meeting_chunks
        """)
        print(f"🕐 Latest chunk: {latest_chunk}")
        
        # Check for potential duplicates
        duplicate_chunks = await conn.fetch("""
            SELECT meeting_id, chunk_index, COUNT(*) as count
            FROM meeting_chunks 
            GROUP BY meeting_id, chunk_index
            HAVING COUNT(*) > 1
            LIMIT 10
        """)
        
        if duplicate_chunks:
            print(f"\n⚠️ DUPLICATE CHUNKS FOUND: {len(duplicate_chunks)}")
            for row in duplicate_chunks:
                print(f"   Meeting {row['meeting_id']}, Chunk {row['chunk_index']}: {row['count']} copies")
        else:
            print("\n✅ No duplicate chunks found")
        
        # Check embeddings table
        print("\n📊 EMBEDDINGS ANALYSIS:")
        print("=" * 30)
        
        total_embeddings = await conn.fetchval("SELECT COUNT(*) FROM meeting_embeddings")
        print(f"🧮 Total embeddings: {total_embeddings}")
        
        recent_embeddings = await conn.fetchval("""
            SELECT COUNT(*) FROM meeting_embeddings 
            WHERE created_at > NOW() - INTERVAL '30 days'
        """)
        print(f"📅 Recent embeddings (30 days): {recent_embeddings}")
        
        latest_embedding = await conn.fetchval("""
            SELECT MAX(created_at) FROM meeting_embeddings
        """)
        print(f"🕐 Latest embedding: {latest_embedding}")
        
        # Check embedding dimensions
        sample_embedding = await conn.fetchrow("""
            SELECT metadata FROM meeting_embeddings 
            WHERE metadata IS NOT NULL 
            LIMIT 1
        """)
        
        if sample_embedding and sample_embedding['metadata']:
            metadata = sample_embedding['metadata']
            if isinstance(metadata, dict) and 'dimensions' in metadata:
                print(f"📐 Embedding dimensions: {metadata['dimensions']}")
        
        # Check for potential duplicate embeddings
        duplicate_embeddings = await conn.fetch("""
            SELECT meeting_id, chunk_index, COUNT(*) as count
            FROM meeting_embeddings 
            GROUP BY meeting_id, chunk_index
            HAVING COUNT(*) > 1
            LIMIT 10
        """)
        
        if duplicate_embeddings:
            print(f"\n⚠️ DUPLICATE EMBEDDINGS FOUND: {len(duplicate_embeddings)}")
            for row in duplicate_embeddings:
                print(f"   Meeting {row['meeting_id']}, Chunk {row['chunk_index']}: {row['count']} copies")
        else:
            print("\n✅ No duplicate embeddings found")
        
        # Summary and recommendations
        print("\n" + "=" * 50)
        print("📋 SUMMARY & RECOMMENDATIONS:")
        
        if latest_chunk and latest_chunk.date() < (datetime.now() - timedelta(days=2)).date():
            print("⚠️ No recent chunks - vectorization may be stalled")
            print("💡 Safe to run vectorization trigger")
        
        if latest_embedding and latest_embedding.date() < (datetime.now() - timedelta(days=2)).date():
            print("⚠️ No recent embeddings - embedding generation may be stalled")
            print("💡 Safe to run embedding generation")
        
        if duplicate_chunks or duplicate_embeddings:
            print("⚠️ Duplicates detected - use force_revectorize=false")
            print("💡 Consider adding unique constraints")
        else:
            print("✅ No duplicates detected - safe to proceed")
        
        await conn.close()
        
    except Exception as e:
        print(f"❌ Database connection error: {e}")
        print("\n💡 Troubleshooting:")
        print("1. Check if DATABASE_URL is correct")
        print("2. Ensure database allows external connections")
        print("3. Verify credentials and permissions")

async def main():
    """Main function."""
    print("🔍 DATABASE STATUS CHECKER")
    print("=" * 50)
    print("This script checks for existing embeddings and potential duplicates.")
    print()
    
    await check_database_status()

if __name__ == "__main__":
    asyncio.run(main())
