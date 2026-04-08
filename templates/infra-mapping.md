# Infrastructure Mapping

> Generated: {{DATE}}
> Source: {{source_infra}}
> Target: {{target_infra}}

## Compute Mapping

| Current Service | Trigger/Entry | Target Service | Migration Effort | Notes |
|---|---|---|---|---|
| | | | Low/Medium/High | |

### Decisions Needed
- [ ] {{decision description}}

## Database Mapping

| Current Table | Entities | Target Tables | Migration Effort |
|---|---|---|---|
| | | | Low/Medium/High |

## Service Mapping

| Current | Target | Change | Effort |
|---|---|---|---|
| | | Keep/Replace/Remove | |

## Environment Variables

| Current Var | Value Source | Target Var | Notes |
|---|---|---|---|
| | | | |

## Network / Routing

| Current | Target | Notes |
|---|---|---|
| API Gateway | ALB | |
| Lambda VPC | ECS VPC | Same or different? |

## IAM / Permissions

| Current Role | Target Role | Permissions Delta |
|---|---|---|
| Lambda execution role | ECS task role | Add: {{...}}, Remove: {{...}} |

## Cost Comparison (estimated)

| Service | Current Monthly | Target Monthly | Delta |
|---|---|---|---|
| Compute | | | |
| Database | | | |
| Other | | | |
| **Total** | | | |
