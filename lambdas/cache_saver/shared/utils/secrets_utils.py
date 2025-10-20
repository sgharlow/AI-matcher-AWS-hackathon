"""Utility functions for AWS Secrets Manager."""

import boto3
import json
import logging
import os
from typing import Dict, Any, Optional
from functools import lru_cache

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_database_credentials(secret_arn: Optional[str] = None) -> Dict[str, Any]:
    """
    Fetch database credentials from AWS Secrets Manager.

    Args:
        secret_arn: ARN of the secret (defaults to DB_SECRET_ARN env var)

    Returns:
        Dictionary containing database credentials:
        {
            "username": str,
            "password": str,
            "host": str,
            "port": int,
            "dbname": str,
            "engine": str
        }

    Raises:
        ValueError: If secret_arn is not provided and DB_SECRET_ARN env var is not set
        Exception: If unable to retrieve secret from Secrets Manager
    """
    secret_arn = secret_arn or os.environ.get("DB_SECRET_ARN")

    if not secret_arn:
        raise ValueError(
            "Database secret ARN not provided. "
            "Set DB_SECRET_ARN environment variable or pass secret_arn parameter."
        )

    try:
        logger.info(f"Fetching database credentials from Secrets Manager: {secret_arn}")

        # Create Secrets Manager client
        # Region is automatically detected from the Lambda environment
        region = os.environ.get("AWS_REGION", "us-east-1")
        session = boto3.session.Session()
        client = session.client(
            service_name='secretsmanager',
            region_name=region
        )

        # Retrieve secret value
        response = client.get_secret_value(SecretId=secret_arn)

        # Parse secret string
        if 'SecretString' in response:
            secret_data = json.loads(response['SecretString'])
        else:
            raise Exception("Secret does not contain SecretString")

        # Extract credentials
        credentials = {
            "username": secret_data.get("username"),
            "password": secret_data.get("password"),
            "host": secret_data.get("host"),
            "port": secret_data.get("port", 5432),
            "dbname": secret_data.get("dbname", "learning_matcher"),
            "engine": secret_data.get("engine", "postgres")
        }

        # Validate required fields
        if not all([credentials["username"], credentials["password"], credentials["host"]]):
            raise ValueError("Secret is missing required fields: username, password, or host")

        logger.info(
            f"Successfully retrieved database credentials for user: {credentials['username']} "
            f"at host: {credentials['host']}"
        )

        return credentials

    except Exception as e:
        logger.error(f"Failed to retrieve database credentials: {str(e)}", exc_info=True)
        raise


def clear_credentials_cache():
    """Clear the cached database credentials."""
    get_database_credentials.cache_clear()
    logger.info("Database credentials cache cleared")
