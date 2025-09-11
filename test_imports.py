"""
Test script to check for import issues in the Railway deployment
"""

print("🔍 Testing imports for Railway deployment...")

try:
    print("1. Testing basic imports...")
    import os
    import json
    import logging
    from datetime import datetime
    print("   ✅ Basic imports successful")
    
    print("2. Testing FastAPI imports...")
    from fastapi import FastAPI, HTTPException, BackgroundTasks
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel, Field
    print("   ✅ FastAPI imports successful")
    
    print("3. Testing database imports...")
    import asyncpg
    print("   ✅ Database imports successful")
    
    print("4. Testing AI/ML imports...")
    import openai
    print("   ✅ OpenAI imports successful")
    
    print("5. Testing optional imports...")
    try:
        from langchain.text_splitter import RecursiveCharacterTextSplitter
        print("   ✅ LangChain imports successful")
    except ImportError as e:
        print(f"   ⚠️  LangChain import failed: {e}")
        print("   📝 This might be the issue - let's check if langchain is in requirements.txt")
    
    print("6. Testing local module imports...")
    try:
        # Test the imports that might be causing issues
        import sys
        sys.path.append('/Users/meganharrison/Documents/github/alleato-rag-vectorize')
        
        from shared.utils.db_utils import db_pool
        print("   ✅ Local db_utils import successful")
        
        # Test the intelligent chunker import
        from services.vectorize.intelligent_chunker import IntelligentChunker
        print("   ✅ IntelligentChunker import successful")
        
    except ImportError as e:
        print(f"   ❌ Local module import failed: {e}")
        print("   📝 This might be causing the Railway deployment to fail")
    
    print("\\n🎉 Import test completed!")
    
except Exception as e:
    print(f"❌ Import test failed: {e}")
