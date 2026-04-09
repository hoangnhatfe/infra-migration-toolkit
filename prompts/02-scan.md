# Phase 2: Scan

## Session type: ISOLATED
## Prereq: `migration.config.json` exists (Phase 1 complete)

## Input
- `migration.config.json` — source path, infra details

## Purpose
Deep-scan the codebase to understand what code touches which infrastructure services. Produces structured analysis files that all subsequent phases read.

## Tasks

### Step 1: Run Graphify

```bash
cd {source_path}
graphify build
```

This generates a knowledge graph of the entire codebase. Copy or symlink the output:
```bash
cp -r .graphify/output .infra-migration/analysis/graphify-output/
```

### Step 2: Analyze DynamoDB usage in code

Search the codebase for all DynamoDB interactions:

```
Search patterns:
- Import: DynamoDBClient, DynamoDBDocumentClient, @aws-sdk/client-dynamodb, @aws-sdk/lib-dynamodb
- Operations: GetCommand, PutCommand, QueryCommand, ScanCommand, UpdateCommand, DeleteCommand, BatchGetCommand, BatchWriteCommand, TransactWriteCommand
- Table names: process.env.TABLE_NAME, tableName, TableName
- Access patterns: what queries are made, with what keys, in what order
```

For EACH DynamoDB table referenced in code, document:

```markdown
### Table: {TABLE_NAME}

**Env var**: `process.env.{VAR_NAME}`
**Files that access it**: [list of files]

**Access patterns**:
| Operation | Key condition | Attributes used | Called from |
|---|---|---|---|
| Query | PK=userId, SK begins_with("order#") | orderId, total, status | app/routes/orders.tsx:45 |
| Put | PK=userId, SK=order#{orderId} | all fields | app/routes/orders.tsx:120 |
| Get | PK=productId | name, price, stock | app/models/product.server.ts:30 |

**GSIs**:
| GSI name | PK | SK | Projected | Used for |
|---|---|---|---|---|
| GSI1 | status | createdAt | ALL | Filter orders by status |
```

Output: `.infra-migration/analysis/dynamodb-tables.md`

### Step 3: Analyze Lambda functions

Search for all Lambda handler definitions:

```
Search patterns:
- exports.handler, module.exports.handler
- serverless.yml / serverless.ts handler definitions
- AWS SAM template.yaml handler references
- remix.config.js server adapter configuration
- Any file that receives (event, context) parameters
```

For EACH Lambda function, document:

```markdown
### Function: {FUNCTION_NAME}

**Handler file**: app/handlers/orders.ts
**Trigger**: API Gateway POST /api/orders
**Runtime**: Node.js 18.x
**Memory**: 512 MB
**Timeout**: 30s
**Env vars**: TABLE_NAME, STRIPE_KEY, SQS_QUEUE_URL
**Layers**: [list]
**Dependencies**: [DynamoDB, SQS, S3]
**Cold start sensitive**: yes/no
```

Output: `.infra-migration/analysis/lambda-functions.md`

### Step 4: Build dependency map

Combine Graphify output + manual analysis to create:

```markdown
# Dependency Map

## Code → Infrastructure Service

| File/Module | DynamoDB | Lambda | S3 | SQS | API GW |
|---|---|---|---|---|---|
| app/routes/orders.tsx | orders-table | orders-handler | | order-queue | POST /orders |
| app/models/user.server.ts | users-table | | avatars-bucket | | |
| app/jobs/process-order.ts | orders-table | process-order | receipts-bucket | order-queue | |

## Infrastructure → Code

| Service | Type | Files that depend on it |
|---|---|---|
| orders-table | DynamoDB | orders.tsx, process-order.ts, admin.tsx |
| users-table | DynamoDB | user.server.ts, auth.server.ts, profile.tsx |
| avatars-bucket | S3 | user.server.ts, upload.tsx |
| order-queue | SQS | orders.tsx, process-order.ts |
```

Output: `.infra-migration/analysis/dependency-map.md`

### Step 5: Create baseline Playwright tests

Before any migration begins, record how the app works NOW. These tests become the regression suite — they must pass before AND after every task.

Start the current app locally:
```bash
cd {source_path}
npm run dev  # or however the app starts
```

Create baseline tests for each critical flow discovered during scanning:

```
tests/e2e/migration/baseline/
├── health.spec.ts         ← API health check, basic connectivity
├── auth.spec.ts           ← Login, logout, session persistence
├── {module}.spec.ts       ← CRUD operations per module (1 file per module)
└── navigation.spec.ts     ← Key page navigation, route loading
```

Example baseline test:
```typescript
// tests/e2e/migration/baseline/auth.spec.ts
import { test, expect } from '@playwright/test';

test('login with valid credentials', async ({ page }) => {
  await page.goto('/login');
  await page.fill('[name=email]', 'test@example.com');
  await page.fill('[name=password]', 'testpass');
  await page.click('button[type=submit]');
  await expect(page).toHaveURL('/dashboard');
});

test('unauthorized access redirects to login', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page).toHaveURL(/\/login/);
});
```

Example API baseline test:
```typescript
// tests/e2e/migration/baseline/orders.spec.ts
import { test, expect } from '@playwright/test';

test('GET /api/orders returns list', async ({ request }) => {
  const res = await request.get('/api/orders');
  expect(res.status()).toBe(200);
  const data = await res.json();
  expect(Array.isArray(data)).toBeTruthy();
});

test('POST /api/orders creates order', async ({ request }) => {
  const res = await request.post('/api/orders', {
    data: { productId: 'test-123', quantity: 1 }
  });
  expect(res.status()).toBe(201);
});
```

Run all baseline tests — they MUST all pass:
```bash
npx playwright test tests/e2e/migration/baseline/
```

If any fail → fix the test (not the app). These tests document current behavior, including quirks.

Output: `tests/e2e/migration/baseline/*.spec.ts` (all passing)

### Step 6: Update config status

```json
{ "status": "phase-3", "phases_completed": ["phase-1", "phase-2"] }
```

## RULES

- **Scan code, not AWS console** — analysis should work even without AWS access (though AWS CLI enriches it)
- **Every DynamoDB operation must be documented** — miss one and the migration will break
- **Note access patterns precisely** — these determine SQL schema design in Phase 4
- **If Graphify fails or is not installed** — proceed with manual code search. Graphify is helpful but not blocking
- **Human reviews analysis before Phase 3** — ask user to confirm table list and function list are complete
