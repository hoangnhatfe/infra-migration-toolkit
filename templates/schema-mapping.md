# Schema Mapping: {{SOURCE_DB}} → {{TARGET_DB}}

> Generated: {{DATE}}

## Entity Mapping

| DynamoDB Entity | PK Pattern | SK Pattern | Aurora Table | Notes |
|---|---|---|---|---|
| | | | | |

## Table Definitions

### {{table_name}}

**Source**: DynamoDB `{{table}}` entity `{{entity}}`
**Target**: Aurora `{{table_name}}`

```sql
CREATE TABLE {{table_name}} (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  -- columns from DynamoDB attributes
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

**Indexes**:
```sql
CREATE INDEX idx_{{table}}_{{field}} ON {{table}}({{field}});
```

## Access Pattern Mapping

| # | DynamoDB Operation | Key Condition | Aurora SQL | Index |
|---|---|---|---|---|
| 1 | | | | |

## Relationships (new in Aurora)

```
{{table_a}} 1──N {{table_b}} (via {{fk_column}})
```

## Data Transformation Rules

| DynamoDB Field | Type | Aurora Column | Type | Transform |
|---|---|---|---|---|
| PK (PREFIX#id) | String | id | UUID | Strip prefix |
| createdAt | Number (epoch ms) | created_at | TIMESTAMPTZ | `new Date(epoch)` |

## ORM Models (Prisma)

```prisma
model {{ModelName}} {
  // fields
}
```

## Migration Script Notes

- Estimated row count: {{N}}
- Migration approach: {{batch scan → transform → insert}}
- Special handling: {{any edge cases}}
