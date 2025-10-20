#!/usr/bin/env python3
"""
Initialize database schema using Lambda invoke.

This script creates a temporary Lambda handler payload to initialize the database schema.
"""

import boto3
import json
import sys

def init_schema():
    """Initialize database schema via Lambda invoke."""

    # Read schema SQL file
    with open('database/schema/schema.sql', 'r') as f:
        schema_sql = f.read()

    # Initialize boto3 client
    lambda_client = boto3.Session(profile_name='wpengine2', region_name='us-east-1').client('lambda')

    # Create a payload that will execute SQL directly
    # We'll use the cache_checker Lambda and invoke it with a special payload
    payload = {
        "init_schema": True,
        "schema_sql": schema_sql
    }

    print("Invoking Lambda function to initialize schema...")
    print("This is a workaround since the DB is in an isolated subnet...")

    # Note: This requires modifying the Lambda handler to support schema initialization
    # For now, let's use a different approach - create a standalone init function

    response = lambda_client.invoke(
        FunctionName='learning-matcher-cache-checker',
        InvocationType='RequestResponse',
        Payload=json.dumps(payload)
    )

    result = json.loads(response['Payload'].read())
    print("\nResponse:")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    init_schema()
