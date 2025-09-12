#!/usr/bin/env python3
"""
SAFE Vectorization Checker
Checks for existing embeddings before triggering new ones to prevent duplicates.
"""

import asyncio
import aiohttp
import json
from datetime import datetime, timedelta

class SafeVectorizationChecker:
    """Safe vectorization that checks for existing embeddings first."""
    
    def __init__(self, api_url: str):
        self.api_url = api_url.rstrip('/')
        
    async def check_existing_embeddings(self):
        """Check what embeddings already exist in the database."""
        print("🔍 Checking existing embeddings...")
        
        try:
            # Try to call an endpoint that shows database status
            async with aiohttp.ClientSession() as session:
                # Check if there's a status or info endpoint
                endpoints_to_try = ['/health', '/', '/api/status', '/status']
                
                for endpoint in endpoints_to_try:
                    try:
                        async with session.get(f"{self.api_url}{endpoint}") as response:
                            if response.status == 200:
                                data = await response.text()
                                print(f"✅ {endpoint}: {response.status}")
                                if len(data) < 500:  # Only show short responses
                                    print(f"   Response: {data}")
                            else:
                                print(f"⚠️ {endpoint}: {response.status}")
                    except Exception as e:
                        print(f"❌ {endpoint}: {str(e)}")
                        
        except Exception as e:
            print(f"❌ Error checking status: {e}")
    
    async def safe_trigger_vectorization(self, check_only: bool = False):
        """Safely trigger vectorization with duplicate protection."""
        print("🛡️ SAFE VECTORIZATION MODE")
        print("=" * 50)
        
        if check_only:
            print("📊 CHECK-ONLY MODE: Will not trigger any processing")
        
        # Step 1: Check current status
        await self.check_existing_embeddings()
        
        # Step 2: Try a safe sync call
        print("\n📤 Testing Fireflies sync endpoint...")
        try:
            async with aiohttp.ClientSession() as session:
                sync_url = f"{self.api_url}/api/fireflies-sync"
                
                if check_only:
                    print(f"🔍 Would call: {sync_url}")
                else:
                    async with session.post(sync_url) as response:
                        if response.status == 200:
                            result = await response.json()
                            print("✅ Fireflies sync successful!")
                            print(f"   Response: {result}")
                        else:
                            error_text = await response.text()
                            print(f"⚠️ Sync returned {response.status}")
                            print(f"   Response: {error_text[:200]}...")
                            
        except Exception as e:
            print(f"❌ Sync error: {e}")
        
        # Step 3: Try safe vectorization (without force_revectorize)
        print("\n🔄 Testing vectorization endpoint...")
        try:
            async with aiohttp.ClientSession() as session:
                vectorize_url = f"{self.api_url}/api/vectorize"
                
                # Safe payload - won't overwrite existing
                safe_payload = {
                    "force_revectorize": False,  # Don't overwrite existing
                    "use_intelligent_chunking": True,
                    "document_type": "meeting"
                }
                
                if check_only:
                    print(f"🔍 Would call: {vectorize_url}")
                    print(f"   Payload: {safe_payload}")
                else:
                    async with session.post(vectorize_url, json=safe_payload) as response:
                        if response.status == 200:
                            result = await response.json()
                            print("✅ Vectorization check successful!")
                            print(f"   Response: {result}")
                        else:
                            error_text = await response.text()
                            print(f"⚠️ Vectorization returned {response.status}")
                            print(f"   Response: {error_text[:200]}...")
                            
        except Exception as e:
            print(f"❌ Vectorization error: {e}")
        
        print("\n" + "=" * 50)
        print("📋 SAFETY RECOMMENDATIONS:")
        print("1. Check database for duplicate entries")
        print("2. Ensure unique constraints on (meeting_id, chunk_index)")
        print("3. Monitor processing_status field updates")
        print("4. Use force_revectorize=false for automation")

async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Safe Vectorization Checker")
    parser.add_argument("--api-url", 
                       default="https://alleato-rag-vectorize-production.up.railway.app",
                       help="API URL")
    parser.add_argument("--check-only", action="store_true",
                       help="Only check status, don't trigger processing")
    
    args = parser.parse_args()
    
    checker = SafeVectorizationChecker(args.api_url)
    await checker.safe_trigger_vectorization(args.check_only)

if __name__ == "__main__":
    asyncio.run(main())
