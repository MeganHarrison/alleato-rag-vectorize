#!/usr/bin/env python3
"""
DIRECT Railway API Tester
Test the Railway API step by step to see exactly what's happening.
"""

import requests
import json
import asyncpg
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

def test_railway_api_direct():
    """Test Railway API with direct HTTP requests."""
    
    railway_url = 'https://alleato-rag-vectorize-production.up.railway.app'
    
    print("🧪 DIRECT RAILWAY API TEST")
    print("=" * 50)
    print(f"Testing: {railway_url}")
    print()
    
    # Test 1: Health Check
    print("1️⃣ HEALTH CHECK")
    print("-" * 20)
    
    try:
        response = requests.get(f"{railway_url}/health", timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            print("✅ Railway API is responding!")
            try:
                data = response.json()
                print(f"Response: {json.dumps(data, indent=2)}")
            except:
                print(f"Response (text): {response.text}")
        else:
            print(f"❌ Health check failed: {response.status_code}")
            print(f"Error: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Cannot reach Railway API: {e}")
        return False
    
    # Test 2: Check for pending documents
    print(f"\n2️⃣ PENDING DOCUMENTS")
    print("-" * 20)
    
    try:
        response = requests.get(f"{railway_url}/api/documents/pending", timeout=10)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            documents = data.get('documents', [])
            print(f"✅ Found {len(documents)} pending documents")
            
            if documents:
                print("Pending documents:")
                for doc in documents[:3]:  # Show first 3
                    print(f"  • ID: {doc.get('id')}")
                    print(f"    Title: {doc.get('title')}")
                    print(f"    Type: {doc.get('document_type')}")
                    print(f"    Created: {doc.get('created_at')}")
                return documents
            else:
                print("ℹ️ No pending documents found")
                return []
        else:
            print(f"❌ Pending documents check failed: {response.status_code}")
            print(f"Error: {response.text}")
            return []
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Pending documents request failed: {e}")
        return []

def trigger_vectorization_manual(document_id):
    """Manually trigger vectorization for a specific document."""
    
    railway_url = 'https://alleato-rag-vectorize-production.up.railway.app'
    
    print(f"\n3️⃣ MANUAL VECTORIZATION TRIGGER")
    print("-" * 30)
    print(f"Document ID: {document_id}")
    
    payload = {
        "document_id": str(document_id),
        "document_type": "meeting",
        "force_revectorize": False,
        "use_intelligent_chunking": True
    }
    
    print(f"Payload: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(
            f"{railway_url}/api/vectorize",
            json=payload,
            headers={'Content-Type': 'application/json'},
            timeout=30
        )
        
        print(f"Status: {response.status_code}")
        print(f"Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            try:
                data = response.json()
                print(f"✅ Vectorization Response:")
                print(json.dumps(data, indent=2))
                
                # Check if successful
                if data.get('success'):
                    chunks = data.get('chunks_created', 0)
                    embeddings = data.get('embeddings_generated', 0)
                    print(f"\n🎉 SUCCESS!")
                    print(f"   Chunks created: {chunks}")
                    print(f"   Embeddings generated: {embeddings}")
                    return True
                else:
                    error = data.get('error', 'Unknown error')
                    print(f"\n❌ Vectorization failed: {error}")
                    return False
                    
            except json.JSONDecodeError:
                print(f"✅ Response (non-JSON): {response.text}")
                return True  # Might still be successful
        else:
            print(f"❌ Vectorization failed: {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Vectorization request failed: {e}")
        return False

def get_recent_meeting_ids():
    """Get recent meeting IDs from Supabase to test with."""
    
    print(f"\n4️⃣ GETTING RECENT MEETING IDs FROM SUPABASE")
    print("-" * 40)
    
    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        print("❌ DATABASE_URL not found")
        return []
    
    try:
        import asyncio
        
        async def get_meetings():
            conn = await asyncpg.connect(database_url)
            
            # Get recent meetings
            meetings = await conn.fetch("""
                SELECT 
                    id,
                    title,
                    created_at,
                    processing_status
                FROM meetings 
                WHERE created_at > '2024-09-01'
                ORDER BY created_at DESC
                LIMIT 5
            """)
            
            await conn.close()
            return meetings
        
        meetings = asyncio.run(get_meetings())
        
        print(f"Found {len(meetings)} recent meetings:")
        for meeting in meetings:
            print(f"  • {meeting['title']}")
            print(f"    ID: {meeting['id']}")
            print(f"    Status: {meeting['processing_status']}")
            print(f"    Date: {meeting['created_at'].date()}")
            print()
        
        return [str(meeting['id']) for meeting in meetings]
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        return []

def main():
    """Main testing function."""
    
    print("🚀 RAILWAY API DIRECT TESTING")
    print("This will show you exactly what's happening with vectorization")
    print()
    
    # Step 1: Test Railway API
    pending_docs = test_railway_api_direct()
    
    # Step 2: Get meeting IDs to test with
    meeting_ids = get_recent_meeting_ids()
    
    if not meeting_ids:
        print("❌ No meeting IDs found to test with")
        return
    
    # Step 3: Try vectorizing a recent meeting
    test_id = meeting_ids[0]
    print(f"\n🎯 TESTING VECTORIZATION WITH RECENT MEETING")
    print(f"Using meeting ID: {test_id}")
    
    success = trigger_vectorization_manual(test_id)
    
    if success:
        print(f"\n✅ VECTORIZATION TEST SUCCESSFUL!")
        print("The Railway API is working. The issue might be:")
        print("1. No automation is calling the API")
        print("2. Documents aren't being marked as 'pending'")
        print("3. Wrong document IDs being used")
    else:
        print(f"\n❌ VECTORIZATION TEST FAILED!")
        print("The Railway API has issues. Check:")
        print("1. Database connection in Railway")
        print("2. Environment variables in Railway")
        print("3. Railway deployment logs")
    
    print(f"\n🔧 NEXT STEPS:")
    if success:
        print("✅ API works - set up automation to call it regularly")
    else:
        print("❌ Fix Railway API first, then set up automation")

if __name__ == "__main__":
    main()
