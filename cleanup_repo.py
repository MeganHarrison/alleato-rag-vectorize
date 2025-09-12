#!/usr/bin/env python3
"""
Repository Cleanup Script
Organize the alleato-rag-vectorize repository into a proper structure
"""

import os
import shutil
from pathlib import Path

def cleanup_repo():
    """Clean up and organize the repository structure"""
    
    base_path = Path("/Users/meganharrison/Documents/github/alleato-rag-vectorize")
    
    print("🧹 CLEANING UP REPOSITORY STRUCTURE")
    print("===================================")
    
    # Create organized directory structure
    directories = {
        "scripts": "Utility and maintenance scripts",
        "deployment": "Deployment configurations and scripts", 
        "tests": "Test files and validation scripts",
        "docs": "Documentation files",
        "archive": "Old/deprecated files"
    }
    
    # Create directories if they don't exist
    for dir_name in directories.keys():
        dir_path = base_path / dir_name
        dir_path.mkdir(exist_ok=True)
        print(f"📁 Created/verified: {dir_name}/")
    
    # File organization mapping
    file_moves = {
        # Scripts - utility and maintenance
        "scripts": [
            "check_database_status.py",
            "check_insights_status.py", 
            "check_supabase_meetings.py",
            "quick_status_check.py",
            "manual_insights_processing.py",
            "standalone_insights_service.py",
            "enhanced_cross_project_intelligence.py",
            "document_processor.py",
            "webhook_handler.py",
            "trigger_vectorization.py"
        ],
        
        # Deployment files
        "deployment": [
            "railway.json",
            "vercel.json", 
            "start_vectorization_api.sh",
            "quick_railway_test.sh",
            "database_trigger.sql",
            "force_railway_update.py"
        ],
        
        # Test files
        "tests": [
            "coordinated_test.py",
            "coordinated_test_results.json",
            "quick_test_workers.py",
            "worker_test_results.json",
            "safe_vectorization_check.py"
        ],
        
        # Documentation
        "docs": [
            "Enhanced_PM_System_Prompt.py",
            "SETUP_GUIDE.md"
        ],
        
        # Archive - old/deprecated files
        "archive": [
            "fix_existing_worker.py",
            "fix_vectorization_gap.py",
            "immediate_fix.py",
            "process_pending_urgent.py",
            "quick_fix.py",
            "setup_automation.py",
            "setup_cloudflare_worker.py"
        ]
    }
    
    # Move files to appropriate directories
    for target_dir, files in file_moves.items():
        target_path = base_path / target_dir
        
        for file_name in files:
            source_file = base_path / file_name
            target_file = target_path / file_name
            
            if source_file.exists() and not target_file.exists():
                try:
                    shutil.move(str(source_file), str(target_file))
                    print(f"✅ Moved: {file_name} → {target_dir}/")
                except Exception as e:
                    print(f"❌ Failed to move {file_name}: {e}")
    
    print("\n🎯 REPOSITORY STRUCTURE CLEANED!")
    print("New organization:")
    print("├── scripts/          # Utility and maintenance scripts")
    print("├── deployment/       # Deployment configs and scripts") 
    print("├── tests/           # Test files and validation")
    print("├── docs/            # Documentation")
    print("├── archive/         # Old/deprecated files")
    print("├── services/        # Core services (existing)")
    print("├── shared/          # Shared utilities (existing)")
    print("├── supabase/        # Supabase functions and SQL")
    print("└── .github/         # GitHub Actions workflows")

if __name__ == "__main__":
    cleanup_repo()
