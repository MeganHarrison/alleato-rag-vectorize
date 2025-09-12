#!/usr/bin/env python3
"""
Force Railway to recognize and deploy latest GitHub changes
"""

import os
import subprocess
import sys
from datetime import datetime

def run_command(command, description):
    """Run a command and return success status"""
    print(f"🔄 {description}...")
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✅ {description} successful")
            if result.stdout:
                print(f"   Output: {result.stdout.strip()}")
            return True
        else:
            print(f"❌ {description} failed")
            if result.stderr:
                print(f"   Error: {result.stderr.strip()}")
            return False
    except Exception as e:
        print(f"❌ {description} failed with exception: {e}")
        return False

def main():
    print("🚀 FORCING RAILWAY TO UPDATE FROM GITHUB")
    print("=====================================")
    
    # Check if we're in a git repository
    if not os.path.exists('.git'):
        print("❌ Error: Not in a git repository")
        sys.exit(1)
    
    # Get current status
    print("\n📋 Current Git Status:")
    run_command("git status --porcelain", "Checking git status")
    run_command("git log -1 --oneline", "Latest commit")
    run_command("git branch --show-current", "Current branch")
    
    # Check for uncommitted changes
    result = subprocess.run("git diff --quiet && git diff --cached --quiet", 
                          shell=True, capture_output=True)
    if result.returncode != 0:
        print("\n⚠️  You have uncommitted changes!")
        response = input("Do you want to commit them first? (y/N): ")
        if response.lower() == 'y':
            commit_message = input("Enter commit message: ") or f"Update {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            run_command("git add .", "Adding all changes")
            run_command(f'git commit -m "{commit_message}"', "Committing changes")
    
    # Force push to trigger Railway webhook
    print("\n🚀 Forcing Railway Update:")
    
    # Step 1: Make sure we're up to date with remote
    if not run_command("git fetch origin", "Fetching latest from origin"):
        print("❌ Failed to fetch from origin")
        sys.exit(1)
    
    # Step 2: Push current branch to origin to trigger webhook
    current_branch_result = subprocess.run("git branch --show-current", 
                                         shell=True, capture_output=True, text=True)
    if current_branch_result.returncode == 0:
        current_branch = current_branch_result.stdout.strip()
        print(f"📤 Pushing {current_branch} to origin...")
        
        if run_command(f"git push origin {current_branch}", f"Pushing {current_branch}"):
            print("✅ Successfully pushed to GitHub")
            print("\n🎯 RAILWAY UPDATE STEPS:")
            print("1. GitHub webhook should trigger Railway deployment")
            print("2. If Railway still doesn't update, manually trigger:")
            print("   - Open Railway dashboard")
            print("   - Press Cmd/Ctrl + K")
            print("   - Select 'Deploy Latest Commit'")
            print("3. Check deployment logs in Railway dashboard")
            
        else:
            print("❌ Failed to push to GitHub")
            print("\n🔧 MANUAL SOLUTIONS:")
            print("1. Check if you have push permissions to the repository")
            print("2. Try disconnecting and reconnecting GitHub in Railway settings")
            print("3. Check Railway webhook settings in GitHub repo settings")
    
    # Step 3: Create an empty commit to force trigger if needed
    print("\n🔄 Creating empty commit to force Railway webhook...")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    empty_commit_msg = f"Force Railway deployment trigger - {timestamp}"
    
    if run_command(f'git commit --allow-empty -m "{empty_commit_msg}"', "Creating empty commit"):
        if run_command(f"git push origin {current_branch}", "Pushing empty commit"):
            print("✅ Empty commit pushed - this should definitely trigger Railway")
        else:
            print("❌ Failed to push empty commit")
    
    print("\n📊 DEPLOYMENT STATUS:")
    print("- Check Railway dashboard for new deployment")
    print("- Monitor deployment logs for any errors")
    print("- If still not working, check Railway GitHub integration settings")
    
    print("\n🆘 IF RAILWAY STILL DOESN'T UPDATE:")
    print("1. Go to Railway dashboard > Settings > GitHub")
    print("2. Disconnect and reconnect repository")
    print("3. Check webhook settings in GitHub repo > Settings > Webhooks")
    print("4. Try deploying from a different branch then switching back")

if __name__ == "__main__":
    main()
