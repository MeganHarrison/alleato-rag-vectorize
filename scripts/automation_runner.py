#!/usr/bin/env python3
"""
Automated Fireflies Sync and Vectorization Runner
This script should be called by cron jobs or scheduled tasks.
"""

import asyncio
import os
import sys
import logging
import argparse
from datetime import datetime, timedelta
from typing import List, Dict, Any

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class AutomationRunner:
    """Main automation runner for scheduled tasks."""
    
    def __init__(self):
        """Initialize the automation runner."""
        self.api_base_url = os.getenv('API_BASE_URL', 'http://localhost:8000')
        self.fireflies_api_key = os.getenv('FIREFLIES_API_KEY')
        
        if not self.fireflies_api_key:
            logger.warning("FIREFLIES_API_KEY not set - Fireflies sync will be skipped")
    
    async def run_fireflies_sync(self):
        """Run the Fireflies sync task."""
        logger.info("Starting Fireflies sync task...")
        
        try:
            # Import the trigger script
            from trigger_vectorization import VectorizationTrigger
            
            trigger = VectorizationTrigger(self.api_base_url, self.fireflies_api_key)
            
            # Sync meetings from the last 2 hours (for hourly cron)
            await trigger.sync_and_vectorize_all(days_back=1)
            
            logger.info("Fireflies sync task completed successfully")
            
        except Exception as e:
            logger.error(f"Fireflies sync task failed: {e}")
            sys.exit(1)
    
    async def run_vectorization(self):
        """Run the vectorization task for pending meetings."""
        logger.info("Starting vectorization task...")
        
        try:
            # This could query the database for meetings with processing_status = 'pending'
            # and retry vectorization for them
            
            # For now, we'll use a simple approach
            from trigger_vectorization import VectorizationTrigger
            
            trigger = VectorizationTrigger(self.api_base_url, self.fireflies_api_key)
            
            # Check for any meetings from the last day that might need re-processing
            await trigger.sync_and_vectorize_all(days_back=1)
            
            logger.info("Vectorization task completed successfully")
            
        except Exception as e:
            logger.error(f"Vectorization task failed: {e}")
            sys.exit(1)
    
    async def run_insights_generation(self):
        """Run the insights generation task."""
        logger.info("Starting insights generation task...")
        
        try:
            # This would trigger insight generation for recent meetings
            # For now, we'll skip this as it's not implemented yet
            logger.info("Insights generation not yet implemented - skipping")
            
        except Exception as e:
            logger.error(f"Insights generation task failed: {e}")
            sys.exit(1)

async def main():
    """Main function with CLI interface."""
    parser = argparse.ArgumentParser(description="Automation Runner for RAG System")
    parser.add_argument("--task", required=True, 
                       choices=['fireflies-sync', 'vectorization', 'insights-generation'],
                       help="Task to run")
    
    args = parser.parse_args()
    
    runner = AutomationRunner()
    
    if args.task == 'fireflies-sync':
        await runner.run_fireflies_sync()
    elif args.task == 'vectorization':
        await runner.run_vectorization()
    elif args.task == 'insights-generation':
        await runner.run_insights_generation()

if __name__ == "__main__":
    asyncio.run(main())
