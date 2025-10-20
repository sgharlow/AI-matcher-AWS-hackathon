#!/bin/bash
# Cleanup script for AI-Powered Learning Path Matcher
# Destroys all AWS resources created by CDK

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
AWS_PROFILE="${AWS_PROFILE:-wpengine2}"
AWS_REGION="${AWS_REGION:-us-east-1}"
STACK_NAME="LearningMatcherStack"

echo -e "${YELLOW}========================================${NC}"
echo -e "${YELLOW}Learning Path Matcher - Cleanup${NC}"
echo -e "${YELLOW}========================================${NC}"
echo ""
echo "AWS Profile: $AWS_PROFILE"
echo "AWS Region: $AWS_REGION"
echo "Stack Name: $STACK_NAME"
echo ""

# Warning prompt
echo -e "${RED}WARNING: This will destroy all resources including:${NC}"
echo "  - Aurora PostgreSQL database (with all data)"
echo "  - All Lambda functions"
echo "  - Step Functions workflow"
echo "  - API Gateway"
echo "  - VPC and networking"
echo "  - CloudWatch logs"
echo ""
read -p "Are you sure you want to continue? (yes/no): " -r
echo
if [[ ! $REPLY =~ ^yes$ ]]; then
    echo "Cleanup cancelled"
    exit 0
fi

# Check prerequisites
echo -e "${YELLOW}Checking prerequisites...${NC}"

if ! command -v cdk &> /dev/null; then
    echo -e "${RED}ERROR: AWS CDK not found. Please install: npm install -g aws-cdk${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Prerequisites check passed${NC}"
echo ""

# Step 1: Destroy CDK stack
echo -e "${YELLOW}Step 1: Destroying CDK stack...${NC}"
cd infrastructure
cdk destroy $STACK_NAME \
    --profile $AWS_PROFILE \
    --region $AWS_REGION \
    --force

echo -e "${GREEN}✓ Stack destroyed${NC}"
cd ..
echo ""

# Step 2: Clean up CDK outputs
echo -e "${YELLOW}Step 2: Cleaning up local files...${NC}"
rm -f cdk-outputs.json
rm -f .env
rm -rf infrastructure/cdk.out

echo -e "${GREEN}✓ Local files cleaned${NC}"
echo ""

# Step 3: Optional - delete CDK bootstrap stack
read -p "Do you want to delete the CDK bootstrap stack? This affects all CDK deployments in this account/region. (yes/no): " -r
echo
if [[ $REPLY =~ ^yes$ ]]; then
    echo -e "${YELLOW}Deleting CDK bootstrap stack...${NC}"
    aws cloudformation delete-stack \
        --stack-name CDKToolkit \
        --profile $AWS_PROFILE \
        --region $AWS_REGION

    echo -e "${GREEN}✓ CDK bootstrap stack deletion initiated${NC}"
    echo "Note: Stack deletion may take several minutes to complete"
fi
echo ""

# Final summary
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Cleanup Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "All resources have been destroyed."
echo "Note: Database snapshots may remain for recovery purposes."
echo "Check AWS Console to verify all resources are deleted."
echo ""
