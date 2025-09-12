#!/usr/bin/env python3
"""
Emergency Vectorization Trigger Script
Manually triggers vectorization for recent meetings to fix the missing embeddings issue.
"""

import asyncio
import aiohttp
import os
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any

class VectorizationTrigger:
    """Emergency script to trigger vectorization for recent meetings."""
    
    def __init__(self, api_base_url: str, fireflies_api_key: str = None):
        """
        Initialize the trigger script.
        
        Args:
            api_base_url: Base URL of your RAG API (e.g., 'http://localhost:8000')
            fireflies_api_key: Fireflies API key for fetching recent meetings
        """
        self.api_base_url = api_base_url.rstrip('/')
        self.fireflies_api_key = fireflies_api_key or os.getenv('FIREFLIES_API_KEY')
        
    async def get_recent_meetings_from_fireflies(self, days_back: int = 30) -> List[Dict[str, Any]]:
        """Fetch recent meetings from Fireflies that need vectorization."""
        if not self.fireflies_api_key:
            print("⚠️ No Fireflies API key provided. Using mock data.")
            return []
            
        query = """
        query GetRecentMeetings {
            transcripts {
                id
                title
                date
                dateString
                duration
                host_email
                processing_status: privacy
            }
        }
        """
        
        headers = {
            'Authorization': f'Bearer {self.fireflies_api_key}',
            'Content-Type': 'application/json'
        }
        
        payload = {'query': query}
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post('https://api.fireflies.ai/graphql', 
                                      json=payload, 
                                      headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        meetings = data.get('data', {}).get('transcripts', [])
                        
                        # Filter to recent meetings
                        cutoff_date = datetime.now() - timedelta(days=days_back)
                        recent_meetings = []
                        
                        for meeting in meetings:
                            meeting_date = datetime.fromtimestamp(meeting.get('date', 0))
                            if meeting_date > cutoff_date:
                                recent_meetings.append(meeting)
                        
                        return recent_meetings
                    else:
                        print(f"❌ Fireflies API error: {response.status}")
                        return []
                        
        except Exception as e:
            print(f"❌ Error fetching from Fireflies: {e}")
            return []
    
    async def trigger_vectorization(self, meeting_id: str, meeting_title: str = None) -> bool:
        """Trigger vectorization for a specific meeting."""
        try:
            async with aiohttp.ClientSession() as session:
                # First try the meeting-specific endpoint
                vectorize_url = f"{self.api_base_url}/api/vectorize"
                
                payload = {
                    "document_id": meeting_id,
                    "document_type": "meeting",
                    "force_revectorize": True,
                    "use_intelligent_chunking": True
                }
                
                async with session.post(vectorize_url, json=payload) as response:
                    if response.status == 200:
                        result = await response.json()
                        print(f"✅ Vectorized: {meeting_title or meeting_id}")
                        print(f"   Chunks: {result.get('chunks_created', 'N/A')}, Embeddings: {result.get('embeddings_generated', 'N/A')}")
                        return True
                    else:
                        error_text = await response.text()
                        print(f"❌ Failed to vectorize {meeting_title or meeting_id}: {response.status}")
                        print(f"   Error: {error_text}")
                        return False
                        
        except Exception as e:
            print(f"❌ Error triggering vectorization for {meeting_title or meeting_id}: {e}")
            return False
    
    async def sync_and_vectorize_all(self, days_back: int = 30):
        """Sync recent meetings from Fireflies and trigger vectorization."""
        print("🚀 Emergency Vectorization Script")
        print("=" * 50)
        
        # Step 1: Fetch recent meetings
        print(f"📥 Fetching meetings from last {days_back} days...")
        meetings = await self.get_recent_meetings_from_fireflies(days_back)
        
        if not meetings:
            print("⚠️ No recent meetings found or unable to fetch from Fireflies.")
            print("💡 You can manually trigger vectorization with specific meeting IDs.")
            return
        
        print(f"📋 Found {len(meetings)} recent meetings")
        
        # Step 2: Try to sync each meeting first (if sync endpoint exists)
        print("\n📤 Attempting to sync meetings to database...")
        sync_url = f"{self.api_base_url}/api/fireflies-sync"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(sync_url) as response:
                    if response.status == 200:
                        print("✅ Fireflies sync completed")
                    else:
                        print(f"⚠️ Sync endpoint returned {response.status}, continuing with vectorization...")
        except Exception as e:
            print(f"⚠️ Sync endpoint not available: {e}")
            print("Continuing with direct vectorization...")
        
        # Step 3: Trigger vectorization for each meeting
        print("\n🔄 Triggering vectorization for meetings...")
        success_count = 0
        
        for meeting in meetings:
            meeting_id = meeting.get('id')
            meeting_title = meeting.get('title', 'Untitled Meeting')
            
            if await self.trigger_vectorization(meeting_id, meeting_title):
                success_count += 1
            
            # Small delay to avoid overwhelming the API
            await asyncio.sleep(1)
        
        print(f"\n📊 Results: {success_count}/{len(meetings)} meetings successfully vectorized")
        
    async def manual_vectorize(self, meeting_ids: List[str]):
        """Manually vectorize specific meetings by ID."""
        print("🔧 Manual Vectorization Mode")
        print("=" * 50)
        
        success_count = 0
        for meeting_id in meeting_ids:
            if await self.trigger_vectorization(meeting_id):
                success_count += 1
            await asyncio.sleep(1)
        
        print(f"\n📊 Results: {success_count}/{len(meeting_ids)} meetings successfully vectorized")


async def main():
    """Main function with CLI interface."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Emergency Vectorization Trigger Script")
    parser.add_argument("--api-url", required=True, help="Base URL of your RAG API")
    parser.add_argument("--fireflies-key", help="Fireflies API key (or set FIREFLIES_API_KEY env var)")
    parser.add_argument("--days-back", type=int, default=30, help="Days back to sync (default: 30)")
    parser.add_argument("--meeting-ids", nargs="*", help="Specific meeting IDs to vectorize")
    
    args = parser.parse_args()
    
    # Initialize trigger
    trigger = VectorizationTrigger(args.api_url, args.fireflies_key)
    
    if args.meeting_ids:
        # Manual mode
        await trigger.manual_vectorize(args.meeting_ids)
    else:
        # Auto sync mode
        await trigger.sync_and_vectorize_all(args.days_back)


if __name__ == "__main__":
    asyncio.run(main())
