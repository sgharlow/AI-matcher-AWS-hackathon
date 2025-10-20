#!/bin/bash
# Deployment script for AI-Powered Learning Path Matcher
# AWS AI Agent Global Hackathon 2025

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

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Learning Path Matcher - Deployment${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "AWS Profile: $AWS_PROFILE"
echo "AWS Region: $AWS_REGION"
echo "Stack Name: $STACK_NAME"
echo ""

# Check prerequisites
echo -e "${YELLOW}Checking prerequisites...${NC}"

# Check AWS CLI
if ! command -v aws &> /dev/null; then
    echo -e "${RED}ERROR: AWS CLI not found. Please install AWS CLI.${NC}"
    exit 1
fi

# Check AWS CDK
if ! command -v cdk &> /dev/null; then
    echo -e "${RED}ERROR: AWS CDK not found. Please install: npm install -g aws-cdk${NC}"
    exit 1
fi

# Check Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}ERROR: Python 3 not found. Please install Python 3.12+${NC}"
    exit 1
fi

# Check psql
if ! command -v psql &> /dev/null; then
    echo -e "${YELLOW}WARNING: psql not found. You'll need to run schema.sql manually.${NC}"
fi

echo -e "${GREEN}✓ Prerequisites check passed${NC}"
echo ""

# Step 1: Bootstrap CDK (if not already done)
echo -e "${YELLOW}Step 1: Checking CDK bootstrap...${NC}"
if ! aws cloudformation describe-stacks --stack-name CDKToolkit --profile $AWS_PROFILE --region $AWS_REGION &> /dev/null; then
    echo "CDK not bootstrapped. Running bootstrap..."
    cdk bootstrap --profile $AWS_PROFILE --region $AWS_REGION
    echo -e "${GREEN}✓ CDK bootstrapped${NC}"
else
    echo -e "${GREEN}✓ CDK already bootstrapped${NC}"
fi
echo ""

# Step 2: Install Python dependencies (CDK only for deployment)
echo -e "${YELLOW}Step 2: Installing CDK dependencies...${NC}"
pip install aws-cdk-lib==2.120.0 constructs==10.3.0 --quiet
echo -e "${GREEN}✓ CDK dependencies installed${NC}"
echo ""

# Step 3: Synthesize CDK stack
echo -e "${YELLOW}Step 3: Synthesizing CDK stack...${NC}"
cd infrastructure
cdk synth --profile $AWS_PROFILE
echo -e "${GREEN}✓ Stack synthesized${NC}"
echo ""

# Step 4: Deploy CDK stack
echo -e "${YELLOW}Step 4: Deploying CDK stack (this may take 15-20 minutes)...${NC}"
cdk deploy $STACK_NAME \
    --profile $AWS_PROFILE \
    --region $AWS_REGION \
    --require-approval never \
    --outputs-file ../cdk-outputs.json

echo -e "${GREEN}✓ Stack deployed${NC}"
cd ..
echo ""

# Step 5: Extract outputs
echo -e "${YELLOW}Step 5: Extracting deployment outputs...${NC}"

if [ -f cdk-outputs.json ]; then
    API_ENDPOINT=$(jq -r ".${STACK_NAME}.ApiEndpoint" cdk-outputs.json)
    DB_ENDPOINT=$(jq -r ".${STACK_NAME}.DatabaseEndpoint" cdk-outputs.json)
    DB_SECRET_ARN=$(jq -r ".${STACK_NAME}.DatabaseSecretArn" cdk-outputs.json)
    API_KEY_ID=$(jq -r ".${STACK_NAME}.ApiKeyValue" cdk-outputs.json)

    echo "API Endpoint: $API_ENDPOINT"
    echo "Database Endpoint: $DB_ENDPOINT"
    echo "Database Secret ARN: $DB_SECRET_ARN"
    echo "API Key ID: $API_KEY_ID"

    # Save to .env file
    cat > .env <<EOF
API_ENDPOINT=$API_ENDPOINT
DB_ENDPOINT=$DB_ENDPOINT
DB_SECRET_ARN=$DB_SECRET_ARN
API_KEY_ID=$API_KEY_ID
AWS_PROFILE=$AWS_PROFILE
AWS_REGION=$AWS_REGION
EOF

    echo -e "${GREEN}✓ Outputs saved to .env file${NC}"
else
    echo -e "${RED}ERROR: cdk-outputs.json not found${NC}"
    exit 1
fi
echo ""

# Step 6: Get database password
echo -e "${YELLOW}Step 6: Retrieving database password...${NC}"
DB_PASSWORD=$(aws secretsmanager get-secret-value \
    --secret-id $DB_SECRET_ARN \
    --profile $AWS_PROFILE \
    --region $AWS_REGION \
    --query SecretString \
    --output text | jq -r .password)

if [ -z "$DB_PASSWORD" ]; then
    echo -e "${RED}ERROR: Failed to retrieve database password${NC}"
    exit 1
fi

echo "export DB_PASSWORD=$DB_PASSWORD" >> .env
echo -e "${GREEN}✓ Database password retrieved${NC}"
echo ""

# Step 7: Run database schema
echo -e "${YELLOW}Step 7: Creating database schema...${NC}"
if command -v psql &> /dev/null; then
    PGPASSWORD=$DB_PASSWORD psql \
        -h $DB_ENDPOINT \
        -U admin \
        -d learning_matcher \
        -f database/schema/schema.sql \
        -v ON_ERROR_STOP=1

    echo -e "${GREEN}✓ Database schema created${NC}"
else
    echo -e "${YELLOW}WARNING: psql not available. Please run manually:${NC}"
    echo "PGPASSWORD=$DB_PASSWORD psql -h $DB_ENDPOINT -U admin -d learning_matcher -f database/schema/schema.sql"
fi
echo ""

# Step 8: Seed learning paths
echo -e "${YELLOW}Step 8: Seeding learning paths (this may take 5-7 minutes)...${NC}"
python database/seed_data/seed_learning_paths.py \
    --db-endpoint $DB_ENDPOINT \
    --db-password $DB_PASSWORD \
    --categories-file ai-learning-categories-150.txt \
    --bedrock-region $AWS_REGION \
    --bedrock-profile $AWS_PROFILE

echo -e "${GREEN}✓ Learning paths seeded${NC}"
echo ""

# Step 9: Get API key value
echo -e "${YELLOW}Step 9: Retrieving API key...${NC}"
API_KEY_VALUE=$(aws apigateway get-api-key \
    --api-key $API_KEY_ID \
    --include-value \
    --profile $AWS_PROFILE \
    --region $AWS_REGION \
    --query value \
    --output text)

echo "export API_KEY=$API_KEY_VALUE" >> .env
echo -e "${GREEN}✓ API key retrieved${NC}"
echo ""

# Final summary
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "API Endpoint: $API_ENDPOINT"
echo "API Key: $API_KEY_VALUE"
echo ""
echo "Test the API:"
echo "curl -X POST \"${API_ENDPOINT}match\" \\"
echo "  -H \"X-API-Key: $API_KEY_VALUE\" \\"
echo "  -H \"Content-Type: application/json\" \\"
echo "  -d '{\"url\": \"https://www.coursera.org/learn/machine-learning\"}'"
echo ""
echo "All configuration saved to .env file"
echo ""
