# Profile: AWS Lambda → ECS Fargate

## What Changes

| Aspect | Lambda | ECS Fargate |
|---|---|---|
| Runtime | Function invocations | Long-running container |
| Scaling | Auto per-invocation | Task count (min/max) |
| Cold start | Yes (100ms-5s) | No (always warm) |
| Timeout | Max 15 min | No limit |
| Memory | 128MB - 10GB | 512MB - 30GB |
| Cost model | Pay per invocation + duration | Pay per vCPU-hour + memory-hour |
| Deployment | ZIP or container | Container only |
| Networking | Optional VPC | Always in VPC |
| Logs | CloudWatch Logs (auto) | CloudWatch Logs (configure) |
| IAM | Execution role | Task role + execution role |

## Migration Checklist

### Dockerfile
- [ ] Multi-stage build (build + production)
- [ ] Node.js LTS base image (node:20-alpine)
- [ ] npm ci --production for dependencies
- [ ] Non-root user
- [ ] Health check endpoint
- [ ] .dockerignore (node_modules, .git, .env, tests)

### ECS Configuration
- [ ] Task definition (CPU, memory, port, env vars, health check)
- [ ] Service (desired count, deployment config, load balancer)
- [ ] Cluster (Fargate capacity provider)
- [ ] Security group (inbound from ALB only)
- [ ] Task role (same permissions as Lambda execution role)
- [ ] Execution role (ECR pull, CloudWatch logs)
- [ ] Log group + log configuration

### ALB (replaces API Gateway)
- [ ] Application Load Balancer
- [ ] Target group (port 3000, health check path)
- [ ] Listener rules (HTTPS:443 → target group)
- [ ] SSL certificate (ACM)
- [ ] Security group (inbound 443 from internet)

### What to watch out for

**Lambda-specific patterns that need changing:**
- `event` object shape → Express/Remix request object (usually handled by framework)
- `context.getRemainingTimeInMillis()` → no equivalent (no timeout)
- `callback(null, response)` → standard HTTP response
- Lambda Layers → Docker multi-stage or npm packages
- Lambda environment variables → ECS task definition environment / SSM

**Connection management:**
- Lambda: new DB connection per invocation (or reuse in warm container)
- ECS: persistent connection pool — use connection pooling (PgBouncer or Prisma pool)

**Concurrency:**
- Lambda: each invocation is isolated
- ECS: single container handles multiple requests — ensure thread safety

**Cold start → Always-on:**
- Lambda: pay nothing when idle
- ECS: minimum 1 task always running (cost even when idle)
- Consider: ECS auto-scaling to 0 with Application Auto Scaling (if supported)

**Triggers that are NOT HTTP:**
- SQS → Lambda: replace with ECS worker polling SQS, or keep as Lambda
- S3 events → Lambda: keep as Lambda (simplest), or S3 → SNS → ECS worker
- EventBridge → Lambda: replace with ECS scheduled task, or keep as Lambda
- Recommendation: keep non-HTTP Lambdas as-is unless there's a strong reason to migrate

## Cost Estimation Guide

```
Lambda cost = invocations × avg_duration_ms × memory_gb × $0.0000166667/GB-s
ECS cost    = tasks × hours × (cpu_units/1024 × $0.04048 + memory_gb × $0.004445)

Example: 1M requests/month, 200ms avg, 512MB
Lambda: 1M × 0.2s × 0.5GB × $0.0000166667 = ~$1.67/month
ECS (1 task, 0.25 vCPU, 0.5GB): 720h × ($0.01012 + $0.002223) = ~$8.81/month

Lambda is cheaper for low traffic. ECS is cheaper above ~5M requests/month.
```
