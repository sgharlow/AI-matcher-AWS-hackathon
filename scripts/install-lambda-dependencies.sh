#!/bin/bash

# Install Python dependencies for all Lambda functions
# This script installs dependencies from requirements.txt into each Lambda directory

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# All Lambda functions
LAMBDAS=(
    "cache_checker"
    "content_analyzer"
    "hybrid_matcher"
    "cache_saver"
    "api_handler"
    "schema_init"
    "seed_paths"
)

echo "Installing Lambda dependencies..."

for lambda_name in "${LAMBDAS[@]}"; do
    lambda_dir="$PROJECT_ROOT/lambdas/$lambda_name"
    requirements_file="$lambda_dir/requirements.txt"

    if [ ! -d "$lambda_dir" ]; then
        echo "WARNING: Lambda directory not found: $lambda_dir"
        continue
    fi

    if [ ! -f "$requirements_file" ]; then
        echo "  → $lambda_name (no requirements.txt)"
        continue
    fi

    echo "  → $lambda_name"

    # Install dependencies into Lambda directory
    # Use ARM64 platform to match Lambda runtime
    pip install -r "$requirements_file" \
        --target "$lambda_dir" \
        --platform manylinux2014_aarch64 \
        --python-version 3.12 \
        --only-binary=:all: \
        --upgrade \
        --quiet

    echo "    ✓ Installed dependencies"
done

echo "✓ Done installing dependencies for $(echo ${#LAMBDAS[@]}) Lambda functions"
