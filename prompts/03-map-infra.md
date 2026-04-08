# Phase 3: Map Infrastructure

## Session type: ISOLATED
## Input
- `migration.config.json` — source/target infra
- `.infra-migration/analysis/*` — scan results from Phase 2
- Relevant profile(s) from `profiles/`

## Purpose
Create a 1:1 mapping from every current infrastructure component to its target equivalent.

## Tasks

### Step 1: Load profile

Read the relevant profile file(s):
- `profiles/lambda-to-ecs.md` for compute migration
- `profiles/dynamodb-to-aurora.md` for database migration

### Step 2: Map compute

For each Lambda function in `analysis/lambda-functions.md`, map to ECS equivalent:

```markdown
## Compute Mapping

| Lambda function | Trigger | ECS equivalent | Notes |
|---|---|---|---|
| orders-handler | API GW POST /api/orders | Remix route (already exists) | Just needs ECS runtime |
| process-order | SQS queue | ECS background worker / Bull queue | Needs queue adapter |
| scheduled-cleanup | EventBridge cron | ECS scheduled task / cron container | |
| image-resize | S3 event | Keep as Lambda OR move to ECS worker | S3 trigger → SNS → ECS |

### Compute decisions needed:
- [ ] SQS-triggered Lambdas: keep as Lambda or move to ECS worker?
- [ ] EventBridge crons: ECS scheduled tasks or in-app cron (node-cron)?
- [ ] S3 event triggers: keep as Lambda (simplest) or process in ECS?
```

### Step 3: Map database

For each DynamoDB table in `analysis/dynamodb-tables.md`, map to Aurora:

```markdown
## Database Mapping

| DynamoDB table | Single-table entities | Aurora tables (normalized) |
|---|---|---|
| main-table (PK: userId) | User, Order, OrderItem | users, orders, order_items |
| products-table | Product, Category | products, categories |

### Denormalization → Normalization decisions:
- DynamoDB: User + Orders in same table (PK=userId, SK=order#xxx)
- Aurora: Separate `users` and `orders` tables with FK `orders.user_id → users.id`
```

### Step 4: Map services

```markdown
## Service Mapping

| Current | Target | Migration effort |
|---|---|---|
| API Gateway | ALB + Remix built-in routing | Low — Remix already handles routing |
| DynamoDB | Aurora PostgreSQL | High — schema redesign + query rewrite |
| Lambda | ECS Fargate | Medium — Dockerfile + task definition |
| S3 (uploads) | S3 (keep) | None — no change |
| SQS (queues) | SQS (keep) or BullMQ on ECS | Decision needed |
| CloudWatch Logs | CloudWatch Logs (ECS) | Low — different log group format |
| IAM roles (Lambda) | IAM task role (ECS) | Low — different policy shape |
```

### Step 5: Map environment variables

```markdown
## Environment Variables

| Lambda env var | Value/source | ECS equivalent | Notes |
|---|---|---|---|
| TABLE_NAME | main-table | DATABASE_URL | Connection string instead of table name |
| STRIPE_KEY | SSM parameter | Same SSM parameter | No change |
| SQS_QUEUE_URL | queue ARN | Same or BullMQ REDIS_URL | Depends on queue decision |
| AWS_REGION | us-east-1 | Same | Inherited by ECS task role |
```

### Step 6: Output

Write `mapping/infra-mapping.md` with all sections above.

Update config: `"status": "phase-4"`

## RULES

- **Every Lambda function must have a target** — nothing can be "TBD" at the end of this phase
- **Mark decisions needed** — some mappings require user input (e.g., keep SQS or switch to BullMQ)
- **Human reviews mapping** — present the mapping and ask user to confirm or adjust before Phase 4
- **Consider cost implications** — Lambda pay-per-invocation vs ECS always-on. Note if any function has very low traffic (might be cheaper to keep as Lambda)
- **Note breaking changes** — anything that changes API behavior, response format, or timing
