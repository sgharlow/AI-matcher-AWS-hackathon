"""Test cache checker Lambda locally to diagnose issues."""
import sys
import os

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'lambdas', 'cache_checker'))

try:
    # Try importing the handler
    from handler import lambda_handler

    # Test with a simple event
    event = {"url": "https://pytorch.org/tutorials/beginner/basics/intro.html"}
    context = type('obj', (object,), {'request_id': 'test123'})()

    print("Testing cache_checker Lambda...")
    result = lambda_handler(event, context)
    print("SUCCESS:")
    print(result)

except Exception as e:
    print(f"ERROR: {type(e).__name__}: {str(e)}")
    import traceback
    traceback.print_exc()
