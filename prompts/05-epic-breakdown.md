# Phase 5: Epic Breakdown

## Session type: ISOLATED
## Input
- `migration.config.json`
- `analysis/dependency-map.md`
- `mapping/infra-mapping.md`
- `mapping/schema-mapping.md`

## Purpose
Break the entire migration into structured epics and granular tasks. Each task is small enough to implement in one session, test independently, and merge with confidence.

## Tasks

### Step 1: Define epics

Standard epic structure for infra migration:

```
Epic 1: Runtime Setup (ECS + Docker + ALB)
  → Foundation — everything else depends on this
  
Epic 2: Database Schema + ORM
  → Create Aurora schema, configure ORM, connection pooling
  
Epic 3-N: Module Query Rewrite (1 epic per bounded context)
  → Rewrite DynamoDB calls to SQL, module by module
  → Order by dependency: auth first, then modules that depend on auth
  
Epic N+1: Background Jobs Migration
  → SQS-triggered Lambdas → ECS workers or keep as Lambda
  
Epic N+2: CI/CD Pipeline
  → Docker build, ECR push, ECS deploy
  
Epic N+3: Data Migration
  → Backfill scripts, dual-write, verification
  
Epic N+4: Cutover & Monitoring
  → Route switching, monitoring, rollback plan
```

### Step 2: Break each epic into tasks

Each task must be:
- **Implementable in 1 session** (2-4 hours of agent work)
- **Independently testable** (can verify without other tasks)
- **Independently deployable** (can merge without breaking existing functionality)
- **Reversible** (includes rollback instructions)

Example for Epic 1:
```json
{
  "epic": "Runtime Setup",
  "milestone": "infra-runtime",
  "tasks": [
    {
      "id": "RT-1",
      "title": "Create Dockerfile for Remix app",
      "type": "task",
      "priority": "critical",
      "estimate": "2h",
      "depends_on": [],
      "description": "Create multi-stage Dockerfile: build stage (npm ci + remix build) → production stage (node + remix-serve). Include .dockerignore. Test with docker build + docker run locally.",
      "acceptance": "docker build succeeds, docker run starts Remix on port 3000, health check returns 200",
      "rollback": "Delete Dockerfile — no impact on existing Lambda deployment"
    },
    {
      "id": "RT-2",
      "title": "Create ECS task definition and service",
      "type": "task",
      "priority": "critical",
      "estimate": "3h",
      "depends_on": ["RT-1"],
      "description": "Create ECS Fargate task definition with: container from ECR, port 3000, env vars from SSM, 512 CPU / 1024 memory, health check. Create ECS service with desired count 1 in dev.",
      "acceptance": "ECS task runs, container healthy, accessible via task public IP",
      "rollback": "Delete ECS service + task definition — Lambda still serving traffic"
    }
  ]
}
```

### Step 3: Dependency ordering

Use `dependency-map.md` to determine task order:

```
RT-1 (Dockerfile) → RT-2 (ECS) → RT-3 (ALB) → RT-4 (Route53/domain)
     ↓
DB-1 (Aurora instance) → DB-2 (Schema DDL) → DB-3 (Prisma setup)
     ↓
MOD-AUTH-1 (Auth queries) → MOD-USER-1 (User queries) → MOD-ORDER-1 (Order queries)
     ↓
BG-1 (Worker setup) → BG-2 (Queue migration)
     ↓
CICD-1 (Docker build) → CICD-2 (ECS deploy) → CICD-3 (Staging pipeline)
     ↓
DATA-1 (Backfill script) → DATA-2 (Dual write) → DATA-3 (Verify) → DATA-4 (Cutover)
```

### Step 4: Generate epic-plan.json

Output: `.infra-migration/epic-plan.json`

```json
{
  "project": "my-remix-app",
  "created_at": "2026-04-09",
  "total_epics": 8,
  "total_tasks": 32,
  "epics": [
    {
      "id": "epic-1",
      "title": "Runtime Setup (ECS + Docker + ALB)",
      "milestone": "infra-runtime",
      "milestone_start": "2026-04-14",
      "milestone_end": "2026-04-25",
      "priority": "critical",
      "depends_on": [],
      "tasks": [
        {
          "id": "RT-1",
          "title": "Create Dockerfile for Remix app",
          "type": "task",
          "priority": "critical",
          "estimate": "2h",
          "depends_on": [],
          "description": "...",
          "acceptance": "...",
          "rollback": "...",
          "status": "pending",
          "gitlab_issue": null
        }
      ]
    }
  ]
}
```

### Step 5: Present summary to user

```
Migration Plan Summary:

Epic 1: Runtime Setup (4 tasks, ~10h) — critical, no dependencies
Epic 2: Database Schema (5 tasks, ~12h) — critical, after Epic 1
Epic 3: Auth Module Rewrite (3 tasks, ~6h) — high, after Epic 2
Epic 4: User Module Rewrite (4 tasks, ~8h) — high, after Epic 3
Epic 5: Order Module Rewrite (5 tasks, ~10h) — high, after Epic 4
Epic 6: Background Jobs (3 tasks, ~6h) — medium, after Epic 5
Epic 7: CI/CD Pipeline (3 tasks, ~6h) — high, after Epic 1
Epic 8: Data Migration & Cutover (5 tasks, ~12h) — critical, after all

Total: 8 epics, 32 tasks, ~70h estimated
```

Update config: `"status": "phase-6"`

## RULES

- **Each task must have acceptance criteria** — "it works" is not acceptable
- **Each task must have a rollback plan** — infra changes are high-risk
- **No task should take more than 4 hours** — if bigger, split it
- **Dependencies must be explicit** — no implicit "do this first"
- **Estimates are rough** — 2h/3h/4h granularity is fine
- **Human reviews plan** — present full summary and get confirmation before creating tickets
