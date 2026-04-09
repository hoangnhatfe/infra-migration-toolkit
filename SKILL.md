---
name: infra-migration-toolkit
description: >
  Infrastructure migration for cloud-native projects. Migrates compute (Lambda→ECS),
  databases (DynamoDB→Aurora), and services incrementally with human verification at every step.
  Uses Graphify for codebase analysis and pm-gitlab for ticket management.
  8-phase pipeline: Init → Scan → Map → Design Schema → Epic Breakdown → Create Tickets → Execute → Verify.
  Trigger: "infra migration", "migrate infrastructure", "lambda to ecs", "dynamodb to aurora",
  "migrate database", "migrate compute", "infrastructure plan", "create migration tickets".
---

# Infrastructure Migration Toolkit

Migrate cloud infrastructure incrementally — one task at a time, human-verified at every step. Designed for high-risk infrastructure changes where you cannot afford to break production.

## Core Principles

1. **Config once, use forever** — project details collected on first run, persisted in `.infra-migration/migration.config.json`. Never re-asked.
2. **Graphify for deep analysis** — not just file listing. Maps which code touches which infrastructure service.
3. **Epics → GitLab tickets** — structured breakdown synced to GitLab via pm-gitlab skill.
4. **1 task at a time** — each change is small, testable, reversible, and human-reviewed before merge.
5. **Playwright E2E tests at every step** — baseline tests before migration, per-task tests during, full suite after.
6. **Files are memory** — all analysis, mappings, and plans stored in `.infra-migration/` inside the project directory.

## Prerequisites

- **Graphify**: `pip install graphifyy && graphify install` — codebase analysis
- **Playwright**: `npm init playwright@latest` — E2E testing (baseline + per-task + parity)
- **glab CLI**: `glab auth login` — GitLab integration (used by pm-gitlab skill)
- **pm-gitlab skill**: installed in OpenClaw workspace — creates issues, milestones, labels
- **AWS CLI**: configured with credentials — for DynamoDB/Lambda scanning
- **Docker**: for ECS containerization testing
- **Python 3.9+**: for scripts

## Config Persistence

All migration state lives in `{source_path}/.infra-migration/`:

```
{source_path}/.infra-migration/
├── migration.config.json       ← Project config (Phase 1, never re-asked)
├── analysis/                   ← Phase 2: Graphify + infra scan output
│   ├── graphify-output/        ←   Knowledge graph
│   ├── dynamodb-tables.md      ←   DynamoDB table analysis
│   ├── lambda-functions.md     ←   Lambda function analysis
│   └── dependency-map.md       ←   Code → infra service mapping
├── mapping/                    ← Phase 3-4: Infrastructure mapping
│   ├── infra-mapping.md        ←   Service-to-service mapping
│   └── schema-mapping.md       ←   Database schema design
├── schema/                     ← Phase 4: SQL DDL per table
├── epic-plan.json              ← Phase 5: Epics + tasks breakdown
├── gitlab-issues.json          ← Phase 6: Task → GitLab issue URL mapping
└── progress.json               ← Phase 7-8: Execution tracking
```

On session startup: read `migration.config.json`. If missing → run Phase 1. If exists → resume from `status` field.

## Phases

### Phase 1: INIT
Prompt: `prompts/01-init.md`
- Collect: source path, GitLab project, source infra, target infra
- Setup Playwright: `npm init playwright@latest`, create test directory structure
- Verify: glab auth, source path exists, Graphify installed, Playwright installed, AWS CLI configured
- Save: `migration.config.json` (includes testing config)
- **Runs once. All subsequent sessions skip this.**

### Phase 2: SCAN
Prompt: `prompts/02-scan.md`
- Run Graphify on source code → knowledge graph
- Scan DynamoDB tables (via AWS CLI or code analysis): schemas, GSIs, access patterns
- Scan Lambda functions: handlers, triggers, env vars, layers
- Agent analyzes: which files import DynamoDB client, which are Lambda handlers, dependency chain
- **Create baseline Playwright tests** for all critical flows (auth, CRUD per module, navigation)
- Run baseline tests — all must pass before migration begins
- Output: `analysis/` directory + `tests/e2e/migration/baseline/*.spec.ts`
- **Human reviews analysis before proceeding**

### Phase 3: MAP INFRASTRUCTURE
Prompt: `prompts/03-map-infra.md`
- Map each current service → target equivalent
- DynamoDB tables → Aurora tables
- Lambda functions → ECS routes/services
- API Gateway → ALB routing
- Environment variables mapping
- Output: `mapping/infra-mapping.md`
- **Human reviews mapping before proceeding**

### Phase 4: DESIGN SCHEMA
Prompt: `prompts/04-design-schema.md`
- For each DynamoDB table: design normalized SQL schema
- Single-table design → multiple related tables with foreign keys
- GSI queries → SQL indexes
- Access patterns → SQL queries
- Output: `schema/` (per-table SQL DDL), `mapping/schema-mapping.md`
- **Human reviews schema before proceeding**

### Phase 5: EPIC BREAKDOWN
Prompt: `prompts/05-epic-breakdown.md`
- Break migration into epics:
  - Epic 1: Runtime Migration (Docker + ECS + ALB)
  - Epic 2: Database Schema + Migration Scripts
  - Epic 3-N: Module Query Rewrite (1 epic per bounded context)
  - Epic N+1: CI/CD Pipeline Update
  - Epic N+2: Data Migration & Verification
  - Epic N+3: Cutover & Monitoring
- Each epic → tasks with title, description, type, priority, estimate, dependencies
- Output: `epic-plan.json`
- **Human reviews plan before creating tickets**

### Phase 6: CREATE TICKETS
Prompt: `prompts/06-create-tickets.md`
- Read `epic-plan.json`
- Use pm-gitlab (via glab CLI) to create milestones, labels, epics, tasks
- Link tasks by dependency
- Output: `gitlab-issues.json` (task ID → GitLab issue URL)

### Phase 7: EXECUTE TASK (repeatable)
Prompt: `prompts/07-execute-task.md`
- Pick next unfinished task (or user specifies which)
- Read relevant context: task description + schema mapping + infra mapping
- Implement the change
- **Write Playwright test(s) for this task** (API test, UI test, or infra test)
- Run baseline tests (must still pass) + task-specific tests (must pass)
- Create MR on GitLab — **MR cannot be created if baseline tests fail**
- **Human reviews MR before merge**

### Phase 8: VERIFY TASK (after merge)
Prompt: `prompts/08-verify-task.md`
- Verify change works in dev/staging
- **Run full Playwright suite against staging** (baseline + modules + infra)
- If any baseline test fails → revert merge, reopen task
- Update GitLab issue status via glab
- Update `progress.json`
- Suggest next task
- **Repeat Phase 7→8 until all tasks done**

## Integration with pm-gitlab

`epic-plan.json` maps directly to pm-gitlab commands:

| epic-plan.json field | pm-gitlab action |
|---|---|
| `epic.title` | Create epic issue |
| `epic.milestone` | Create milestone with start/end dates |
| `task.title` | Create task issue |
| `task.description` | Issue body (from task-ticket.md template) |
| `task.type` | Label: task / feature / spike |
| `task.priority` | Label: critical / high / medium / low |
| `task.depends_on` | Linked issues |

## Profiles

| Profile | Source → Target |
|---|---|
| `lambda-to-ecs` | AWS Lambda → ECS Fargate |
| `dynamodb-to-aurora` | DynamoDB → Aurora PostgreSQL |
| `dynamodb-to-mysql` | DynamoDB → Aurora MySQL |
| `custom` | Any → Any (blank template) |

## Commands

```bash
# Scan DynamoDB tables (requires AWS CLI)
python3 scripts/scan_dynamodb.py --region us-east-1

# Scan Lambda functions
python3 scripts/scan_lambda.py --region us-east-1

# Generate epic plan from analysis
python3 scripts/generate_epic_plan.py --config .infra-migration/migration.config.json

# Sync epic plan to GitLab
python3 scripts/sync_gitlab.py --plan .infra-migration/epic-plan.json --project group/my-app
```

## Key Rules

- **1 task = 1 MR** — never bundle multiple infrastructure changes
- **Human reviews every phase gate** — no auto-proceeding past analysis, mapping, schema, or plan
- **Human reviews every MR** — agent creates MR, human merges
- **Baseline tests are sacred** — never modify baseline tests to make a migration pass. Fix the code.
- **Every task adds at least 1 Playwright test** — no MR without a corresponding E2E test
- **Baseline must pass before AND after every task** — regression = revert
- **Config never re-asked** — read from `migration.config.json`
- **Strangler fig pattern** — old and new run in parallel, migrate route by route
- **Rollback plan per task** — each task description includes how to revert
- **Test in staging first** — never deploy infra changes directly to production
