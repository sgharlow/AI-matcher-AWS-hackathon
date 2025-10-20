"""CDK Stack for AI-Powered Learning Path Matcher."""

from aws_cdk import (
    Stack,
    Duration,
    CfnOutput,
    RemovalPolicy,
    aws_ec2 as ec2,
    aws_rds as rds,
    aws_lambda as lambda_,
    aws_apigateway as apigw,
    aws_stepfunctions as sfn,
    aws_stepfunctions_tasks as tasks,
    aws_logs as logs,
    aws_iam as iam,
    aws_secretsmanager as secretsmanager,
    aws_cloudwatch as cloudwatch,
)
from constructs import Construct


class LearningMatcherStack(Stack):
    """Learning Matcher infrastructure stack."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # ====================================================================
        # VPC for Aurora Serverless v2
        # ====================================================================

        vpc = ec2.Vpc(
            self, "LearningMatcherVPC",
            max_azs=2,
            nat_gateways=1,  # Cost optimization: single NAT for dev/hackathon
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Isolated",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24
                )
            ]
        )

        # ====================================================================
        # Aurora PostgreSQL Serverless v2 with pgvector
        # ====================================================================

        # Database credentials secret
        db_secret = secretsmanager.Secret(
            self, "DatabaseSecret",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                secret_string_template='{"username": "dbadmin"}',
                generate_string_key="password",
                exclude_characters='/@" \'\\',
                password_length=32
            )
        )

        # Database security group
        db_security_group = ec2.SecurityGroup(
            self, "DatabaseSecurityGroup",
            vpc=vpc,
            description="Security group for Aurora PostgreSQL",
            allow_all_outbound=True
        )

        # Aurora Serverless v2 cluster
        db_cluster = rds.DatabaseCluster(
            self, "LearningMatcherDB",
            engine=rds.DatabaseClusterEngine.aurora_postgres(
                version=rds.AuroraPostgresEngineVersion.VER_15_5  # Use 15.5 which has pgvector support
            ),
            credentials=rds.Credentials.from_secret(db_secret),
            writer=rds.ClusterInstance.serverless_v2(
                "Writer",
                scale_with_writer=True
            ),
            readers=[
                rds.ClusterInstance.serverless_v2(
                    "Reader",
                    scale_with_writer=True
                )
            ],
            serverless_v2_min_capacity=0.5,  # 0.5 ACU minimum
            serverless_v2_max_capacity=1.0,  # 1 ACU maximum for cost control
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
            ),
            security_groups=[db_security_group],
            default_database_name="learning_matcher",
            # parameter_group will use default for aurora-postgresql16
            backup=rds.BackupProps(
                retention=Duration.days(7)
            ),
            removal_policy=RemovalPolicy.SNAPSHOT  # Snapshot on deletion
        )

        # ====================================================================
        # Lambda Execution Role with Bedrock permissions
        # ====================================================================

        lambda_role = iam.Role(
            self, "LambdaExecutionRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSLambdaVPCAccessExecutionRole"
                ),
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "AWSXRayDaemonWriteAccess"
                )
            ]
        )

        # Bedrock permissions (all models - foundation models and inference profiles)
        # Note: US inference profiles can route to us-east-1, us-east-2, or us-west-2
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "bedrock:InvokeModel",
                    "bedrock:InvokeModelWithResponseStream"
                ],
                resources=[
                    # All Bedrock models in all regions (for inference profile routing)
                    "arn:aws:bedrock:*::foundation-model/*",
                    # All inference profiles (cross-account pattern)
                    f"arn:aws:bedrock:*:{self.account}:inference-profile/*"
                ]
            )
        )

        # AWS Marketplace permissions for inference profiles
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "aws-marketplace:ViewSubscriptions",
                    "aws-marketplace:Subscribe"
                ],
                resources=["*"]
            )
        )

        # Database secret access
        db_secret.grant_read(lambda_role)

        # Lambda security group
        lambda_security_group = ec2.SecurityGroup(
            self, "LambdaSecurityGroup",
            vpc=vpc,
            description="Security group for Lambda functions",
            allow_all_outbound=True
        )

        # Allow Lambda to connect to database
        db_security_group.add_ingress_rule(
            peer=lambda_security_group,
            connection=ec2.Port.tcp(5432),
            description="Allow Lambda to access Aurora PostgreSQL"
        )

        # ====================================================================
        # Shared Lambda Layer for dependencies
        # ====================================================================

        # Dependencies Lambda Layer (asyncpg, pydantic, requests, beautifulsoup4)
        dependencies_layer = lambda_.LayerVersion(
            self, "DependenciesLayer",
            code=lambda_.Code.from_asset("layers/asyncpg-layer"),
            compatible_runtimes=[lambda_.Runtime.PYTHON_3_12],
            compatible_architectures=[lambda_.Architecture.X86_64],
            description="asyncpg, pydantic, requests, beautifulsoup4 for Lambda Python 3.12 x86_64"
        )

        # ====================================================================
        # Lambda Functions
        # ====================================================================

        # Common Lambda configuration
        lambda_common_props = {
            "runtime": lambda_.Runtime.PYTHON_3_12,
            "architecture": lambda_.Architecture.X86_64,
            "vpc": vpc,
            "vpc_subnets": ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            "security_groups": [lambda_security_group],
            "role": lambda_role,
            "timeout": Duration.seconds(30),
            "memory_size": 512,
            "tracing": lambda_.Tracing.ACTIVE,
            "layers": [dependencies_layer],  # Add dependencies layer
            "environment": {
                "DB_HOST": db_cluster.cluster_endpoint.hostname,
                "DB_SECRET_ARN": db_secret.secret_arn,
                "LOG_LEVEL": "INFO",
                "AWS_ACCOUNT_ID": self.account
                # AWS_REGION is automatically set by Lambda runtime
            }
        }

        # Cache Checker Lambda
        cache_checker_lambda = lambda_.Function(
            self, "CacheCheckerLambda",
            **lambda_common_props,
            function_name="learning-matcher-cache-checker",
            code=lambda_.Code.from_asset("../lambdas/cache_checker"),
            handler="handler.lambda_handler",
            description="Check content cache"
        )

        # Content Analyzer Lambda (higher memory and timeout for Bedrock calls)
        content_analyzer_lambda = lambda_.Function(
            self, "ContentAnalyzerLambda",
            **{**lambda_common_props, "memory_size": 1024, "timeout": Duration.seconds(90)},
            function_name="learning-matcher-content-analyzer",
            code=lambda_.Code.from_asset("../lambdas/content_analyzer"),
            handler="handler.lambda_handler",
            description="Analyze URL content with Bedrock"
        )

        # Hybrid Matcher Lambda
        hybrid_matcher_lambda = lambda_.Function(
            self, "HybridMatcherLambda",
            **{**lambda_common_props, "memory_size": 1024},
            function_name="learning-matcher-hybrid-matcher",
            code=lambda_.Code.from_asset("../lambdas/hybrid_matcher"),
            handler="handler.lambda_handler",
            description="Hybrid vector + keyword matching"
        )

        # Cache Saver Lambda
        cache_saver_lambda = lambda_.Function(
            self, "CacheSaverLambda",
            **lambda_common_props,
            function_name="learning-matcher-cache-saver",
            code=lambda_.Code.from_asset("../lambdas/cache_saver"),
            handler="handler.lambda_handler",
            description="Save results to cache"
        )

        # Schema Init Lambda (one-time use for database initialization)
        schema_init_lambda = lambda_.Function(
            self, "SchemaInitLambda",
            **{**lambda_common_props, "timeout": Duration.seconds(60)},
            function_name="learning-matcher-schema-init",
            code=lambda_.Code.from_asset("../lambdas/schema_init"),
            handler="handler.lambda_handler",
            description="One-time database schema initialization"
        )

        # Seed Paths Lambda (one-time use for seeding learning paths)
        seed_paths_lambda = lambda_.Function(
            self, "SeedPathsLambda",
            **{**lambda_common_props, "timeout": Duration.seconds(900), "memory_size": 1024},
            function_name="learning-matcher-seed-paths",
            code=lambda_.Code.from_asset("../lambdas/seed_paths"),
            handler="handler.lambda_handler",
            description="One-time seeding of 159 learning paths with embeddings"
        )

        # ====================================================================
        # Step Functions Express Workflow
        # ====================================================================

        # Define workflow tasks
        cache_check_task = tasks.LambdaInvoke(
            self, "CheckCache",
            lambda_function=cache_checker_lambda,
            output_path="$.Payload"
        )

        analyze_content_task = tasks.LambdaInvoke(
            self, "AnalyzeContent",
            lambda_function=content_analyzer_lambda,
            output_path="$.Payload"
        )

        hybrid_match_task = tasks.LambdaInvoke(
            self, "HybridMatch",
            lambda_function=hybrid_matcher_lambda,
            output_path="$.Payload"
        )

        save_cache_task = tasks.LambdaInvoke(
            self, "SaveCache",
            lambda_function=cache_saver_lambda,
            output_path="$.Payload"
        )

        # Define workflow
        # Cache hit path: return cached result
        # Cache miss path: analyze → (skip if low confidence OR match) → save → return

        cache_hit_choice = sfn.Choice(self, "CacheHitChoice")

        # Add choice to skip matching if extraction confidence is too low
        skip_matching_choice = sfn.Choice(self, "SkipMatchingChoice")

        # Pass state to set empty matches for uncategorized content
        set_uncategorized_task = sfn.Pass(
            self, "SetUncategorized",
            parameters={
                "request_id.$": "$.request_id",
                "url.$": "$.url",
                "include_reasoning.$": "$.include_reasoning",
                "metadata.$": "$.metadata",
                "embedding.$": "$.embedding",
                "keywords.$": "$.keywords",
                "extraction_confidence.$": "$.extraction_confidence",
                "skip_matching.$": "$.skip_matching",
                "analysis_time_ms.$": "$.analysis_time_ms",
                "matches": [],
                "suggested_new_path": None,
                "matching_time_ms": 0
            }
        )

        # Build the skip matching branch
        skip_matching_branch = set_uncategorized_task

        # Build the normal matching branch
        normal_matching_branch = hybrid_match_task

        # Connect branches to choice and then to save
        analyze_content_task.next(skip_matching_choice)
        skip_matching_choice.when(
            sfn.Condition.boolean_equals("$.skip_matching", True),
            skip_matching_branch
        )
        skip_matching_choice.otherwise(normal_matching_branch)

        # Both branches converge at save_cache_task
        skip_matching_branch.next(save_cache_task)
        normal_matching_branch.next(save_cache_task)

        # After saving, return result
        save_cache_task.next(sfn.Succeed(self, "ReturnResult"))

        # Main workflow definition
        workflow_definition = (
            cache_check_task
            .next(cache_hit_choice
                .when(
                    sfn.Condition.boolean_equals("$.cache_hit", True),
                    sfn.Succeed(self, "ReturnCachedResult")
                )
                .otherwise(analyze_content_task)
            )
        )

        # Create Step Functions Express Workflow
        workflow = sfn.StateMachine(
            self, "LearningMatcherWorkflow",
            state_machine_name="LearningMatcherWorkflow",
            state_machine_type=sfn.StateMachineType.EXPRESS,
            definition_body=sfn.DefinitionBody.from_chainable(workflow_definition),
            logs=sfn.LogOptions(
                destination=logs.LogGroup(
                    self, "WorkflowLogGroup",
                    log_group_name="/aws/states/LearningMatcherWorkflow",
                    retention=logs.RetentionDays.ONE_WEEK,
                    removal_policy=RemovalPolicy.DESTROY
                ),
                level=sfn.LogLevel.ALL
            ),
            tracing_enabled=True
        )

        # ====================================================================
        # API Gateway
        # ====================================================================

        # Separate role for API Handler to avoid circular dependency
        api_handler_role = iam.Role(
            self, "APIHandlerRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSLambdaVPCAccessExecutionRole"
                ),
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "AWSXRayDaemonWriteAccess"
                )
            ]
        )

        # Grant permission to execute Step Functions workflow
        api_handler_role.add_to_policy(
            iam.PolicyStatement(
                actions=["states:StartSyncExecution"],
                resources=[workflow.state_machine_arn]
            )
        )

        # Grant database secret access to API handler
        db_secret.grant_read(api_handler_role)

        # API Handler Lambda (created after workflow to have ARN available)
        api_handler_env = lambda_common_props["environment"].copy()
        api_handler_env["WORKFLOW_ARN"] = workflow.state_machine_arn

        api_handler_lambda = lambda_.Function(
            self, "APIHandlerLambda",
            runtime=lambda_common_props["runtime"],
            architecture=lambda_common_props["architecture"],
            vpc=lambda_common_props["vpc"],
            vpc_subnets=lambda_common_props["vpc_subnets"],
            security_groups=lambda_common_props["security_groups"],
            role=api_handler_role,  # Use separate role
            timeout=Duration.seconds(120),  # Longer timeout for API + Step Functions
            memory_size=lambda_common_props["memory_size"],
            tracing=lambda_common_props["tracing"],
            layers=lambda_common_props["layers"],  # Add dependencies layer
            environment=api_handler_env,
            function_name="learning-matcher-api-handler",
            code=lambda_.Code.from_asset("../lambdas/api_handler"),
            handler="handler.lambda_handler",
            description="API Gateway entry point"
        )

        # Create API with auto-deployment
        api = apigw.RestApi(
            self, "LearningMatcherAPI",
            rest_api_name="Learning Matcher API",
            description="AI-Powered Learning Path Matcher",
            deploy_options=apigw.StageOptions(
                stage_name="v1",
                throttling_rate_limit=100,
                throttling_burst_limit=200,
                logging_level=apigw.MethodLoggingLevel.INFO,
                data_trace_enabled=True,
                tracing_enabled=True
            )
        )

        # Lambda integration
        api_integration = apigw.LambdaIntegration(
            api_handler_lambda,
            proxy=True
        )

        # POST /match endpoint
        match_resource = api.root.add_resource("match")
        match_resource.add_method(
            "POST",
            api_integration,
            api_key_required=False
        )

        # POST /feedback endpoint
        feedback_resource = api.root.add_resource("feedback")
        feedback_resource.add_method(
            "POST",
            api_integration,
            api_key_required=False
        )

        # GET /health endpoint
        health_resource = api.root.add_resource("health")
        health_resource.add_method(
            "GET",
            api_integration,
            api_key_required=False
        )

        # ====================================================================
        # CloudWatch Dashboard and Alarms
        # ====================================================================

        # Create dashboard
        dashboard = cloudwatch.Dashboard(
            self, "LearningMatcherDashboard",
            dashboard_name="LearningMatcherMetrics"
        )

        # API Gateway metrics
        api_requests = api.metric_count(period=Duration.minutes(5))
        api_latency = api.metric_latency(period=Duration.minutes(5))
        api_4xx_errors = api.metric_client_error(period=Duration.minutes(5))
        api_5xx_errors = api.metric_server_error(period=Duration.minutes(5))

        # Lambda metrics for API handler
        api_handler_errors = api_handler_lambda.metric_errors(period=Duration.minutes(5))
        api_handler_duration = api_handler_lambda.metric_duration(period=Duration.minutes(5))
        api_handler_invocations = api_handler_lambda.metric_invocations(period=Duration.minutes(5))

        # Step Functions metrics
        workflow_executions = cloudwatch.Metric(
            namespace="AWS/States",
            metric_name="ExecutionsFailed",
            dimensions_map={"StateMachineArn": workflow.state_machine_arn},
            statistic="Sum",
            period=Duration.minutes(5)
        )

        # Add widgets to dashboard
        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="API Request Volume",
                left=[api_requests],
                width=12
            ),
            cloudwatch.GraphWidget(
                title="API Latency (ms)",
                left=[api_latency],
                width=12
            )
        )

        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="API Errors",
                left=[api_4xx_errors, api_5xx_errors],
                width=12
            ),
            cloudwatch.GraphWidget(
                title="Lambda Performance",
                left=[api_handler_invocations],
                right=[api_handler_duration],
                width=12
            )
        )

        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Lambda Errors",
                left=[api_handler_errors],
                width=12
            ),
            cloudwatch.GraphWidget(
                title="Workflow Failures",
                left=[workflow_executions],
                width=12
            )
        )

        # Create alarms
        # High error rate alarm
        high_error_alarm = cloudwatch.Alarm(
            self, "HighErrorRateAlarm",
            alarm_name="LearningMatcher-HighErrorRate",
            metric=api_5xx_errors,
            threshold=10,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="Alert when 5XX error rate exceeds threshold"
        )

        # High latency alarm
        high_latency_alarm = cloudwatch.Alarm(
            self, "HighLatencyAlarm",
            alarm_name="LearningMatcher-HighLatency",
            metric=api_latency,
            threshold=10000,  # 10 seconds
            evaluation_periods=3,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="Alert when API latency exceeds 10 seconds"
        )

        # Lambda errors alarm
        lambda_errors_alarm = cloudwatch.Alarm(
            self, "LambdaErrorsAlarm",
            alarm_name="LearningMatcher-LambdaErrors",
            metric=api_handler_errors,
            threshold=5,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="Alert when Lambda error count exceeds threshold"
        )

        # ====================================================================
        # Outputs
        # ====================================================================

        CfnOutput(
            self, "ApiEndpoint",
            value=api.url,
            description="API Gateway endpoint URL"
        )

        CfnOutput(
            self, "DatabaseEndpoint",
            value=db_cluster.cluster_endpoint.hostname,
            description="Aurora PostgreSQL endpoint"
        )

        CfnOutput(
            self, "DatabaseSecretArn",
            value=db_secret.secret_arn,
            description="Database credentials secret ARN"
        )

        CfnOutput(
            self, "WorkflowArn",
            value=workflow.state_machine_arn,
            description="Step Functions workflow ARN"
        )
