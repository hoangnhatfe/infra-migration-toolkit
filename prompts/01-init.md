# Phase 1: Init

## Session type: INTERACTIVE (with user)

## Purpose
Collect project details and persist config. This phase runs ONCE — all subsequent sessions read the config file.

## On session startup

Check if `migration.config.json` exists in the project directory:
- If YES → read it, print status summary, skip to the phase indicated by `status` field
- If NO → run this phase

## Tasks

### Step 1: Collect project info

Ask the user for:

1. **Source code path** — where is the project on disk?
2. **GitLab project** — full path like `group/project-name` (for ticket creation)
3. **Source infrastructure** — what compute, database, and services are currently used?
4. **Target infrastructure** — what should it migrate to?

Example conversation:
```
Agent: What's the path to your project source code?
User: ~/projects/my-remix-app

Agent: What's the GitLab project path for tracking tickets?
User: backend-team/my-remix-app

Agent: What infrastructure does the project currently use?
User: Lambda for compute, DynamoDB for database, API Gateway, S3, SQS

Agent: What should it migrate to?
User: ECS Fargate for compute, Aurora PostgreSQL for database, keep S3, replace API Gateway with ALB
```

### Step 2: Verify prerequisites

```bash
# Check glab auth
glab auth status

# Check source path exists
ls {source_path}/package.json  # or equivalent

# Check Graphify installed
graphify --version

# Check AWS CLI
aws sts get-caller-identity
```

Report any missing prerequisites. Do NOT proceed until all verified.

### Step 2b: Setup Playwright

If Playwright is not already in the project:

```bash
cd {source_path}
npm init playwright@latest -- --yes --browser chromium --lang ts
```

This creates `playwright.config.ts`, `tests/` directory, and installs Chromium.

Create the migration test directory:
```bash
mkdir -p {source_path}/tests/e2e/migration/{baseline,modules,infra,parity}
```

Verify:
```bash
npx playwright --version
```

### Step 3: Create config directory and file

```bash
mkdir -p {source_path}/.infra-migration
```

Write `migration.config.json`:

```json
{
  "project_name": "{derived from directory name or package.json}",
  "source_path": "{absolute path}",
  "gitlab_project": "{user provided}",
  "source_infra": {
    "compute": "lambda",
    "database": "dynamodb",
    "other": ["s3", "sqs", "api-gateway"]
  },
  "target_infra": {
    "compute": "ecs-fargate",
    "database": "aurora-postgresql",
    "other": ["s3", "alb"]
  },
  "profiles": ["lambda-to-ecs", "dynamodb-to-aurora"],
  "testing": {
    "framework": "playwright",
    "base_url_old": "http://localhost:3000",
    "base_url_new": "http://localhost:3001",
    "test_dir": "tests/e2e/migration"
  },
  "created_at": "{DATE}",
  "status": "phase-2",
  "phases_completed": ["phase-1"]
}
```

### Step 4: Load relevant profiles

Based on source/target infra, read the matching profile files:
- `profiles/lambda-to-ecs.md` if compute migration
- `profiles/dynamodb-to-aurora.md` if database migration
- `profiles/custom.md` if no matching profile

Present a summary to the user:
```
Config saved. Here's your migration plan:

Project: my-remix-app
Source: Lambda + DynamoDB + API Gateway + S3 + SQS
Target: ECS Fargate + Aurora PostgreSQL + ALB + S3

Profiles loaded:
- lambda-to-ecs: Dockerfile, ECS task def, ALB routing
- dynamodb-to-aurora: Schema normalization, query rewrite, data migration

Next step: Phase 2 — Scan codebase with Graphify + analyze infra usage
Run when ready.
```

## RULES

- **Never hardcode paths** — always read from user input or config file
- **Absolute paths only** — resolve `~` to full path before saving
- **Verify before saving** — don't save config if prerequisites fail
- **Config is source of truth** — once saved, never ask these questions again
