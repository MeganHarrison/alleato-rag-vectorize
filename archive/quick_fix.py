#!/usr/bin/env python3
"""
IMMEDIATE FIX: Manual Vectorization Trigger
Run this script to immediately fix the missing embeddings issue.
"""

import asyncio
import aiohttp
import os
from typing import Optional

async def quick_fix_vectorization(api_url: str, meeting_ids: Optional[list] = None):
    """
    Quick fix to trigger vectorization for recent meetings.
    
    Args:
        api_url: Your API URL (e.g., 'https://your-api.onrender.com' or 'http://localhost:8000')
        meeting_ids: Optional list of specific meeting IDs to process
    """
    print("🚨 EMERGENCY VECTORIZATION FIX")
    print("=" * 50)
    
    # If no specific meeting IDs provided, try to fetch recent ones
    if not meeting_ids:
        print("📋 No specific meeting IDs provided.")
        print("💡 You can run this script with specific meeting IDs:")
        print("   python quick_fix.py --api-url YOUR_API_URL --meeting-ids ID1 ID2 ID3")
        print("\n🔄 Attempting to trigger bulk vectorization...")
        
        # Try to trigger the general vectorization endpoint
        try:
            async with aiohttp.ClientSession() as session:
                # Try the fireflies sync endpoint first
                sync_url = f"{api_url.rstrip('/')}/api/fireflies-sync"
                print(f"📤 Calling sync endpoint: {sync_url}")
                
                async with session.post(sync_url) as response:
                    if response.status == 200:
                        result = await response.json()
                        print("✅ Fireflies sync successful!")
                        print(f"   Response: {result}")
                    else:
                        error_text = await response.text()
                        print(f"⚠️ Sync endpoint returned {response.status}: {error_text}")
                        
                # Try the general vectorization endpoint
                vectorize_url = f"{api_url.rstrip('/')}/api/vectorize"
                print(f"🔄 Calling vectorization endpoint: {vectorize_url}")
                
                # Try with a generic payload
                payload = {
                    "force_revectorize": True,
                    "use_intelligent_chunking": True
                }
                
                async with session.post(vectorize_url, json=payload) as response:
                    if response.status == 200:
                        result = await response.json()
                        print("✅ Vectorization triggered successfully!")
                        print(f"   Response: {result}")
                    else:
                        error_text = await response.text()
                        print(f"⚠️ Vectorization endpoint returned {response.status}: {error_text}")
                        
        except Exception as e:
            print(f"❌ Error calling API: {e}")
            
    else:
        # Process specific meeting IDs
        print(f"🎯 Processing {len(meeting_ids)} specific meetings...")
        
        success_count = 0
        for meeting_id in meeting_ids:
            try:
                async with aiohttp.ClientSession() as session:
                    vectorize_url = f"{api_url.rstrip('/')}/api/vectorize"
                    
                    payload = {
                        "document_id": meeting_id,
                        "document_type": "meeting",
                        "force_revectorize": True,
                        "use_intelligent_chunking": True
                    }
                    
                    async with session.post(vectorize_url, json=payload) as response:
                        if response.status == 200:
                            result = await response.json()
                            print(f"✅ Vectorized meeting: {meeting_id}")
                            print(f"   Chunks: {result.get('chunks_created', 'N/A')}")
                            print(f"   Embeddings: {result.get('embeddings_generated', 'N/A')}")
                            success_count += 1
                        else:
                            error_text = await response.text()
                            print(f"❌ Failed to vectorize {meeting_id}: {response.status}")
                            print(f"   Error: {error_text}")
                            
            except Exception as e:
                print(f"❌ Error processing {meeting_id}: {e}")
                
            # Small delay between requests
            await asyncio.sleep(0.5)
            
        print(f"\n📊 Results: {success_count}/{len(meeting_ids)} meetings processed successfully")
    
    print("\n" + "=" * 50)
    print("🎯 NEXT STEPS:")
    print("1. Check your chunks table for new embeddings")
    print("2. Set up proper automation using setup_automation.py")
    print("3. Deploy the cron jobs to prevent this issue in the future")

async def main():
    """Main function with simple CLI."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Quick Fix for Missing Embeddings")
    parser.add_argument("--api-url", required=True, 
                       help="Your API URL (e.g., https://your-api.onrender.com)")
    parser.add_argument("--meeting-ids", nargs="*", 
                       help="Specific meeting IDs to process")
    
    args = parser.parse_args()
    
    await quick_fix_vectorization(args.api_url, args.meeting_ids)

if __name__ == "__main__":
    print("⚡ QUICK FIX SCRIPT FOR MISSING EMBEDDINGS")
    print("This script will attempt to trigger vectorization immediately.")
    print("Make sure your API is running before executing.\n")
    
    asyncio.run(main())
