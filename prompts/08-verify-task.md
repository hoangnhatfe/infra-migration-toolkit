# Phase 8: Verify Task

## Session type: ISOLATED
## Input
- `migration.config.json`
- `epic-plan.json`
- `progress.json`
- `gitlab-issues.json`

## Purpose
After human merges the MR, verify the change works in dev/staging, update GitLab issue status, and suggest the next task.

## Tasks

### Step 1: Check MR status

```bash
glab mr list --state merged -R {gitlab_project}
```

Identify which task's MR was just merged.

### Step 2: Verify in dev/staging

Run verification appropriate to the task type:

**Compute tasks:**
```bash
# Check ECS service status
aws ecs describe-services --cluster {cluster} --services {service}

# Check ALB target health
aws elbv2 describe-target-health --target-group-arn {tg-arn}

# Hit health check endpoint
curl https://staging.example.com/healthcheck
```

**Database tasks:**
```bash
# Check Aurora connectivity
psql $DATABASE_URL -c "SELECT 1"

# Verify schema
psql $DATABASE_URL -c "\dt"

# Run ORM migration check
npx prisma migrate status
```

**Module rewrite tasks:**
```bash
# Run module-specific tests
npm test -- --grep "{module name}"

# Compare old vs new behavior
# Call same endpoint on Lambda version and ECS version, diff responses
```

### Step 2b: Run full Playwright suite against staging

After infra-level checks pass, run the complete E2E suite:

```bash
BASE_URL=https://staging.example.com npx playwright test tests/e2e/migration/
```

This runs:
- **Baseline tests** → verify no regression from the merged change
- **Module tests** → verify the migrated module works
- **Infra tests** → verify compute/network layer

**If any baseline test fails** → the merge introduced a regression. Action:
1. Do NOT close the GitLab issue
2. Revert the merge or create a hotfix
3. Reopen the task with a note about what broke
4. Do NOT proceed to the next task

**Optional — Parity test** (run against both old and new):
```bash
# Test against old system (Lambda)
BASE_URL=http://old-system.example.com npx playwright test tests/e2e/migration/parity/

# Test against new system (ECS)
BASE_URL=http://new-system.example.com npx playwright test tests/e2e/migration/parity/

# Compare results — both should pass
```

### Step 3: Update GitLab issue

```bash
# Close the task issue
glab issue update {issue_iid} --state close -R {gitlab_project}

# Add completion comment
glab issue note {issue_iid} -m "Verified in staging. MR merged and deployed." -R {gitlab_project}
```

### Step 4: Update progress

Update `progress.json`:
```json
{
  "tasks": {
    "RT-2": { "status": "completed", "mr_url": "...", "completed_at": "2026-04-11", "verified_at": "2026-04-11" }
  }
}
```

Update `epic-plan.json`: set task status to `"completed"`

Check if epic is complete (all tasks done):
```bash
# If all tasks in an epic are completed, close the epic issue
glab issue update {epic_iid} --state close -R {gitlab_project}
```

### Step 5: Suggest next task

Read `epic-plan.json`, find next available task:

```
Task RT-2 verified and completed.

Epic 1 progress: 2/4 tasks done
  - RT-1: completed
  - RT-2: completed  
  - RT-3: pending ← NEXT
  - RT-4: pending (depends on RT-3)

Overall progress: 5/32 tasks (16%)

Next task: RT-3 — Configure ALB and target group
Ready to start? Or would you like to work on something else?
```

### Step 6: Generate progress report (optional)

If user asks or if a milestone is near completion:

```bash
# Use pm-gitlab skill to generate progress report
# Agent reads epic-plan.json + progress.json → formatted report
```

## RULES

- **Verify before closing** — do not close GitLab issue until change is verified working
- **If verification fails** — reopen the task, create a follow-up bug issue, do NOT proceed to next task
- **Update all tracking files** — progress.json, epic-plan.json, GitLab issue status
- **Always suggest next task** — keep momentum, don't leave user wondering what's next
- **Celebrate milestones** — when an epic completes, note it clearly
