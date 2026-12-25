#!/bin/bash
# Deploy script for the starter-repo
# This script commits and pushes changes to GitHub

set -e

echo "=== Deploying Machine Coding Starter ==="

# Check if we're in a git repo
if [ ! -d ".git" ]; then
    echo "Error: Not in a git repository"
    exit 1
fi

# Stage all changes
echo "Staging changes..."
git add .

# Show what will be committed
echo ""
echo "Files to be committed:"
git diff --cached --name-only | head -20

# Commit
echo ""
echo "Committing..."
git commit -m "feat: update deployment config (render.yaml, Dockerfile, auto-port detection)"

# Push
echo "Pushing to GitHub..."
git push origin main

echo ""
echo "=== Deployment Complete ==="
echo "Render/Railway will auto-deploy based on render.yaml or Dockerfile"