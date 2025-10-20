#!/usr/bin/env python3
"""CDK app entry point for Learning Matcher Stack."""

import aws_cdk as cdk
from stack import LearningMatcherStack

app = cdk.App()

LearningMatcherStack(
    app,
    "LearningMatcherStack",
    env=cdk.Environment(
        account=app.node.try_get_context("account"),
        region=app.node.try_get_context("region") or "us-east-1"
    ),
    description="AI-Powered Learning Path Matcher - AWS AI Agent Hackathon 2025"
)

app.synth()
