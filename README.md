# Infrastructure Migration Toolkit

Migrate cloud infrastructure incrementally — one task at a time, human-verified at every step. Designed for high-risk infrastructure changes where you cannot afford to break production.

## Use Case

You have a working application on Stack A and need to move to Stack B without downtime:

```
Lambda + DynamoDB + API Gateway  →  ECS + Aurora + ALB
```

This skill breaks that migration into small, testable, reversible tasks — each tracked as a GitLab issue, each reviewed by a human before merge.

## How It Works

```
Phase 1: INIT         Collect project info, save config (once)
Phase 2: SCAN         Graphify + AWS CLI → analyze codebase + infra
Phase 3: MAP          Map each current service → target equivalent
Phase 4: SCHEMA       Design normalized SQL schema from DynamoDB
Phase 5: BREAKDOWN    Break into epics + granular tasks
Phase 6: TICKETS      Push epics/tasks to GitLab via pm-gitlab
Phase 7: EXECUTE      Pick 1 task → implement → test → MR (repeat)
Phase 8: VERIFY       After merge → verify → close ticket → next task
```

Phase 7→8 repeats until all tasks are done. Each cycle is one small, safe change.

## Quick Start

```
Tell your agent: "Migrate my Remix app from Lambda + DynamoDB to ECS + Aurora"
```

The agent will:
1. Ask for your project path and GitLab project
2. Scan your codebase with Graphify
3. Analyze DynamoDB tables and Lambda functions
4. Design the Aurora schema
5. Break everything into epics and tasks
6. Create GitLab milestones and issues
7. Start working on tasks one at a time

## Config Persistence

Project details are collected once and saved to `.infra-migration/migration.config.json` inside your project directory. The agent never asks the same question twice.

```
your-project/
└── .infra-migration/
    ├── migration.config.json    ← collected once in Phase 1
    ├── analysis/                ← Graphify output, DynamoDB/Lambda analysis
    ├── mapping/                 ← infra mapping, schema design
    ├── schema/                  ← SQL DDL files
    ├── epic-plan.json           ← epics + tasks
    ├── gitlab-issues.json       ← task → GitLab issue mapping
    └── progress.json            ← execution tracking
```

## Integration with pm-gitlab

The skill outputs structured task definitions that map directly to pm-gitlab commands:

- Epics → GitLab epic issues + milestones
- Tasks → GitLab task issues with labels, priorities, acceptance criteria
- Dependencies → linked issues
- Progress → milestone completion tracking + reports

## Profiles

| Profile | Source → Target |
|---|---|
| `lambda-to-ecs` | AWS Lambda → ECS Fargate (Dockerfile, task def, ALB, routing) |
| `dynamodb-to-aurora` | DynamoDB → Aurora PostgreSQL (schema normalization, query rewrite, data migration) |
| `custom` | Any → Any (blank template) |

## Prerequisites

| Tool | Purpose | Install |
|---|---|---|
| Graphify | Codebase analysis → knowledge graph | `pip install graphifyy && graphify install` |
| glab CLI | GitLab ticket management | `brew install glab` + `glab auth login` |
| pm-gitlab | OpenClaw skill for GitLab PM | Copy to `skills/pm-gitlab/` |
| AWS CLI | DynamoDB/Lambda scanning | `brew install awscli` + `aws configure` |
| Docker | ECS container testing | Docker Desktop |
| Python 3.9+ | Scripts | Pre-installed on macOS |

## Scripts

```bash
# Scan DynamoDB tables
python3 scripts/scan_dynamodb.py --region us-east-1

# Scan Lambda functions
python3 scripts/scan_lambda.py --region us-east-1 --prefix my-app

# Sync epic plan to GitLab
python3 scripts/sync_gitlab.py --plan .infra-migration/epic-plan.json --project group/my-app

# Preview without creating (dry run)
python3 scripts/sync_gitlab.py --plan .infra-migration/epic-plan.json --project group/my-app --dry-run
```

## File Structure

```
infra-migration-toolkit/
├── SKILL.md                           # Agent manifest + pipeline
├── README.md                          # This file
├── prompts/                           # 8 phase prompts
│   ├── 01-init.md                     #   Collect project info
│   ├── 02-scan.md                     #   Graphify + infra analysis
│   ├── 03-map-infra.md                #   Service-to-service mapping
│   ├── 04-design-schema.md            #   DynamoDB → SQL schema
│   ├── 05-epic-breakdown.md           #   Epics + tasks
│   ├── 06-create-tickets.md           #   Push to GitLab
│   ├── 07-execute-task.md             #   Implement 1 task
│   └── 08-verify-task.md              #   Verify + next task
├── templates/                         # Output templates
│   ├── migration-config.json
│   ├── epic-plan.json
│   ├── schema-mapping.md
│   ├── infra-mapping.md
│   └── task-ticket.md
├── profiles/                          # Infra-specific guides
│   ├── lambda-to-ecs.md
│   ├── dynamodb-to-aurora.md
│   └── custom.md
└── scripts/                           # Automation
    ├── scan_dynamodb.py               #   DynamoDB table analysis
    ├── scan_lambda.py                 #   Lambda function analysis
    └── sync_gitlab.py                 #   Epic plan → GitLab issues
```

## Design Principles

1. **1 task = 1 MR** — never bundle multiple infra changes
2. **Human at every gate** — analysis, mapping, schema, plan, and every MR reviewed by human
3. **Strangler fig** — old and new run in parallel, migrate route by route
4. **Rollback plan per task** — every task includes how to revert
5. **Config once** — project details persisted, never re-asked
6. **Files are memory** — all state in `.infra-migration/`, portable and version-controllable
