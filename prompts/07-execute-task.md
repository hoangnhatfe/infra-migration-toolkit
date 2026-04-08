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

### Step 3: Test

Run tests appropriate to the task:
```bash
# Unit tests
npm test

# Docker build test
docker build -t test-app .
docker run -p 3000:3000 test-app

# Database migration test
npx prisma migrate dev

# Integration test against staging
npm run test:integration
```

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
