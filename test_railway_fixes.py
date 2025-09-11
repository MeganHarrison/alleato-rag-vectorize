#!/usr/bin/env python3
"""
Test script to verify Railway deployment fixes.
"""

import os
import asyncio
import logging
from typing import Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_database_connection():
    """Test database connection."""
    try:
        from shared.utils.db_utils import initialize_database, health_check
        
        logger.info("Testing database connection...")
        await initialize_database()
        
        health = await health_check()
        logger.info(f"Database health: {health}")
        
        return health.get('status') == 'healthy'
        
    except Exception as e:
        logger.error(f"Database connection test failed: {e}")
        return False

async def test_vectorization_service():
    """Test vectorization service initialization."""
    try:
        from services.vectorize.main import VectorizationService
        
        logger.info("Testing vectorization service...")
        service = VectorizationService()
        await service.initialize()
        
        logger.info("Vectorization service initialized successfully")
        return True
        
    except Exception as e:
        logger.error(f"Vectorization service test failed: {e}")
        return False

async def test_environment_variables():
    """Test environment variables."""
    logger.info("Testing environment variables...")
    
    database_url = os.getenv("DATABASE_URL")
    openai_key = os.getenv("OPENAI_API_KEY")
    port = os.getenv("PORT")
    
    results = {
        'DATABASE_URL': bool(database_url),
        'OPENAI_API_KEY': bool(openai_key),
        'PORT': bool(port)
    }
    
    logger.info(f"Environment variables: {results}")
    return results

async def main():
    """Run all tests."""
    logger.info("🔍 Running Railway deployment verification tests...")
    
    # Test environment variables
    env_results = await test_environment_variables()
    
    # Test database connection
    db_success = await test_database_connection()
    
    # Test vectorization service
    service_success = await test_vectorization_service()
    
    # Summary
    logger.info("\n" + "="*50)
    logger.info("TEST RESULTS SUMMARY")
    logger.info("="*50)
    logger.info(f"Environment Variables: {env_results}")
    logger.info(f"Database Connection: {'✅ PASS' if db_success else '❌ FAIL'}")
    logger.info(f"Vectorization Service: {'✅ PASS' if service_success else '❌ FAIL'}")
    
    if db_success and service_success:
        logger.info("🎉 All tests passed! Railway deployment should work.")
        return True
    else:
        logger.error("❌ Some tests failed. Check the issues above.")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)
