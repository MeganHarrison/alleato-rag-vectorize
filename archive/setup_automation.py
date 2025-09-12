#!/usr/bin/env python3
"""
Deploy Automation Fix Script
Sets up proper automation for the RAG vectorization system.
"""

import json
import os
from pathlib import Path

def create_vercel_cron_config():
    """Create Vercel cron configuration for automated sync."""
    vercel_config = {
        "functions": {
            "app/api/cron/fireflies-sync/route.ts": {
                "maxDuration": 300
            },
            "app/api/cron/vectorization/route.ts": {
                "maxDuration": 300
            },
            "app/api/cron/insights-generation/route.ts": {
                "maxDuration": 300
            }
        },
        "crons": [
            {
                "path": "/api/cron/fireflies-sync",
                "schedule": "0 * * * *"
            },
            {
                "path": "/api/cron/vectorization", 
                "schedule": "15 * * * *"
            },
            {
                "path": "/api/cron/insights-generation",
                "schedule": "30 * * * *"
            }
        ]
    }
    
    return json.dumps(vercel_config, indent=2)

def create_render_cron_config():
    """Create Render cron job configuration."""
    render_yaml = """
services:
  - type: web
    name: rag-agent-api
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app:app --host 0.0.0.0 --port $PORT
    envVars:
      - key: OPENAI_API_KEY
        sync: false
      - key: SUPABASE_URL
        sync: false
      - key: SUPABASE_ANON_KEY
        sync: false
      - key: FIREFLIES_API_KEY
        sync: false

  - type: cron
    name: fireflies-sync-cron
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: python scripts/automation_runner.py --task fireflies-sync
    schedule: "0 * * * *"
    envVars:
      - key: OPENAI_API_KEY
        sync: false
      - key: SUPABASE_URL
        sync: false
      - key: FIREFLIES_API_KEY
        sync: false

  - type: cron
    name: vectorization-cron
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: python scripts/automation_runner.py --task vectorization
    schedule: "15 * * * *"
    envVars:
      - key: OPENAI_API_KEY
        sync: false
      - key: SUPABASE_URL
        sync: false
"""
    return render_yaml

def create_automation_runner():
    """Create the actual automation runner script."""
    automation_script = '''#!/usr/bin/env python3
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
'''
    return automation_script

def create_deployment_configs():
    """Create all deployment configuration files."""
    base_path = Path("/Users/meganharrison/Documents/github/alleato-rag-vectorize")
    
    # Create Vercel config
    vercel_config_path = base_path / "vercel.json"
    with open(vercel_config_path, 'w') as f:
        f.write(create_vercel_cron_config())
    print(f"✅ Created Vercel config: {vercel_config_path}")
    
    # Create Render config
    render_config_path = base_path / "render.yaml"
    with open(render_config_path, 'w') as f:
        f.write(create_render_cron_config())
    print(f"✅ Created Render config: {render_config_path}")
    
    # Create automation runner
    scripts_dir = base_path / "scripts"
    scripts_dir.mkdir(exist_ok=True)
    
    automation_script_path = scripts_dir / "automation_runner.py"
    with open(automation_script_path, 'w') as f:
        f.write(create_automation_runner())
    print(f"✅ Created automation runner: {automation_script_path}")
    
    # Make scripts executable
    os.chmod(automation_script_path, 0o755)
    
    return {
        "vercel": vercel_config_path,
        "render": render_config_path,
        "automation": automation_script_path
    }

if __name__ == "__main__":
    print("🚀 Creating Deployment Automation Configs...")
    print("=" * 50)
    
    configs = create_deployment_configs()
    
    print("\n📋 Deployment Instructions:")
    print("=" * 50)
    print("\n🔧 For Vercel Deployment:")
    print("1. Commit and push the vercel.json file")
    print("2. Deploy to Vercel - cron jobs will run automatically")
    print("3. Set environment variables in Vercel dashboard")
    
    print("\n🔧 For Render Deployment:")
    print("1. Use render.yaml for configuration")
    print("2. Create separate cron job services in Render")
    print("3. Set environment variables in each service")
    
    print("\n🔧 For Manual Setup:")
    print("1. Use scripts/automation_runner.py")
    print("2. Set up cron jobs on your server:")
    print("   0 * * * * cd /path/to/repo && python scripts/automation_runner.py --task fireflies-sync")
    print("   15 * * * * cd /path/to/repo && python scripts/automation_runner.py --task vectorization")
    
    print("\n✅ Automation setup complete!")
