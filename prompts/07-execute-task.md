# Phase 7: Execute Task

## Session type: ISOLATED (1 session per task)
## Input
- `migration.config.json` — project paths
- `epic-plan.json` — task details
- `gitlab-issues.json` — issue URLs
- `mapping/infra-mapping.md` + `mapping/schema-mapping.md` — context
- `progress.json` — what's done, what's next

## Purpose
Pick one task, implement it, test it, create a merge request. One task at a time.

## On session startup

1. Read `migration.config.json` for project context
2. Read `progress.json` to find the next unfinished task
3. Or user says "work on task RT-3" to pick a specific task

### Determine next task
```
Read epic-plan.json
Find first task where status = "pending" AND all depends_on tasks have status = "completed"
```

If user doesn't specify, suggest:
```
Next available task: RT-2 — Create ECS task definition and service
Dependencies met: RT-1 (completed)
Estimated effort: 3h

Start working on this task? Or specify a different one.
```

## Tasks

### Step 1: Load task context

Read from `epic-plan.json`:
- Task title, description, acceptance criteria
- Dependencies (and verify they're completed)
- Rollback plan

Read relevant mapping files:
- If database task → read `schema-mapping.md` + relevant `.sql` file
- If compute task → read `infra-mapping.md`
- If module rewrite → read `dependency-map.md` + `schema-mapping.md`

### Step 2: Implement

Work in the source code directory (`source_path` from config).

**For compute tasks (Docker, ECS, ALB):**
- Create/modify config files (Dockerfile, task-definition.json, etc.)
- Test locally when possible (docker build, docker run)

**For database tasks (schema, ORM):**
- Create SQL DDL files or Prisma schema changes
- Run migrations locally against dev Aurora instance
- Test with sample queries

**For module rewrite tasks:**
- Replace DynamoDB SDK calls with SQL/ORM queries
- Keep the same function signatures — only change the data layer
- Run existing tests (they should still pass with new data layer)

**For CI/CD tasks:**
- Create/modify pipeline config (GitHub Actions, GitLab CI, etc.)
- Test pipeline locally if possible

### Step 2b: Write Playwright tests for this task

Every task MUST have at least one Playwright test. Write tests BEFORE verifying (TDD for infra).

**Database migration tasks** → `tests/e2e/migration/modules/{module}.spec.ts`:
```typescript
import { test, expect } from '@playwright/test';

test.describe('Orders module (Aurora)', () => {
  test('create order', async ({ request }) => {
    const res = await request.post('/api/orders', { data: { productId: 'p1', quantity: 2 } });
    expect(res.status()).toBe(201);
    const order = await res.json();
    expect(order.id).toBeTruthy();
  });

  test('list orders', async ({ request }) => {
    const res = await request.get('/api/orders');
    expect(res.status()).toBe(200);
    const data = await res.json();
    expect(Array.isArray(data)).toBeTruthy();
  });

  test('order relationships resolve', async ({ request }) => {
    const res = await request.get('/api/orders/test-id?include=items');
    expect(res.status()).toBe(200);
    const order = await res.json();
    expect(order.items).toBeDefined();
  });
});
```

**Compute migration tasks** → `tests/e2e/migration/infra/{component}.spec.ts`:
```typescript
test('ECS health check', async ({ request }) => {
  const res = await request.get('/healthcheck');
  expect(res.status()).toBe(200);
});

test('all API routes respond', async ({ request }) => {
  const routes = ['/api/users', '/api/orders', '/api/products'];
  for (const route of routes) {
    const res = await request.get(route);
    expect(res.ok()).toBeTruthy();
  }
});
```

**UI-impacting tasks** → `tests/e2e/migration/modules/{module}-ui.spec.ts`:
```typescript
test('dashboard loads with data after migration', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page.locator('table')).toBeVisible();
  await expect(page.locator('tr')).toHaveCount({ minimum: 1 });
});
```

### Step 3: Test

Run tests in order — **stop if any fail**:

```bash
# 1. Baseline tests MUST still pass (regression check)
npx playwright test tests/e2e/migration/baseline/

# 2. Task-specific tests MUST pass
npx playwright test tests/e2e/migration/modules/{module}.spec.ts
# or
npx playwright test tests/e2e/migration/infra/{component}.spec.ts

# 3. Unit tests
npm test

# 4. Docker build test (if compute task)
docker build -t test-app .
docker run -p 3000:3000 test-app
```

**MR cannot be created if baseline tests fail.** If baseline tests break, fix the implementation — not the tests.

### Step 4: Create merge request

```bash
# Create branch
git checkout -b infra/{task-id}

# Commit changes
git add -A
git commit -m "{task-id}: {task title}

{brief description of what changed}

Part of: {epic title}
GitLab issue: #{issue_iid}"

# Push and create MR
git push -u origin infra/{task-id}

glab mr create \
  --title "{task-id}: {task title}" \
  --description "Closes #{issue_iid}

## Changes
{list of files changed and why}

## Testing
{what was tested and how}

## Rollback
{rollback plan from epic-plan.json}" \
  -R {gitlab_project}
```

### Step 5: Update progress

Update `progress.json`:
```json
{
  "tasks": {
    "RT-1": { "status": "completed", "mr_url": "...", "completed_at": "2026-04-10" },
    "RT-2": { "status": "in_review", "mr_url": "...", "started_at": "2026-04-11" }
  },
  "current_task": "RT-2",
  "last_updated": "2026-04-11"
}
```

Update `epic-plan.json`: set task status to `"in_review"`

Notify user:
```
Task RT-2 implemented and MR created.
MR: https://gitlab.com/.../merge_requests/5
GitLab issue: https://gitlab.com/.../issues/4

Please review the MR. After merge, I'll verify and move to the next task.
Next task after this: RT-3 — Configure ALB and target group
```

## RULES

- **1 task per session** — do not bundle multiple tasks
- **Check dependencies first** — do not start a task if its dependencies are not completed
- **Test before MR** — every MR must include evidence of testing
- **Rollback plan in MR description** — copied from epic-plan.json
- **Do not merge** — create MR, human reviews and merges
- **Branch naming**: `infra/{task-id}` (e.g., `infra/RT-2`)
- **Commit message references issue** — `Closes #4` or `Part of #1`
