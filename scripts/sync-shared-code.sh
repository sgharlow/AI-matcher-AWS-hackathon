#!/bin/bash

# Sync shared code to Lambda functions that need it
# This script copies the shared directory into Lambda functions that import it

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SHARED_DIR="$PROJECT_ROOT/shared"

# Lambda functions that use shared code
LAMBDAS_WITH_SHARED=(
    "cache_checker"
    "content_analyzer"
    "hybrid_matcher"
    "cache_saver"
)

echo "Syncing shared code to Lambda functions..."

for lambda_name in "${LAMBDAS_WITH_SHARED[@]}"; do
    lambda_dir="$PROJECT_ROOT/lambdas/$lambda_name"

    if [ ! -d "$lambda_dir" ]; then
        echo "WARNING: Lambda directory not found: $lambda_dir"
        continue
    fi

    echo "  → $lambda_name"

    # Remove existing shared directory if it exists
    if [ -d "$lambda_dir/shared" ]; then
        rm -rf "$lambda_dir/shared"
    fi

    # Copy shared directory
    cp -r "$SHARED_DIR" "$lambda_dir/"

    echo "    ✓ Synced shared code"
done

echo "✓ Done syncing shared code to $(echo ${#LAMBDAS_WITH_SHARED[@]}) Lambda functions"
