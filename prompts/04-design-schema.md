# Phase 4: Design Schema

## Session type: ISOLATED (may split into multiple sessions for many tables)
## Input
- `analysis/dynamodb-tables.md` — current table schemas and access patterns
- `mapping/infra-mapping.md` — database mapping decisions
- Relevant profile: `profiles/dynamodb-to-aurora.md`

## Purpose
Design the normalized SQL schema for Aurora, mapping every DynamoDB access pattern to an equivalent SQL query.

## Tasks

### Step 1: Normalize single-table design

DynamoDB single-table design packs multiple entity types into one table using composite keys. Unpack each:

```
DynamoDB single-table:
  PK=USER#123, SK=PROFILE        → users table
  PK=USER#123, SK=ORDER#456      → orders table  
  PK=USER#123, SK=ORDER#456#ITEM#1 → order_items table
  PK=PRODUCT#789, SK=PRODUCT#789  → products table

Aurora normalized:
  users (id, email, name, created_at)
  orders (id, user_id FK→users, total, status, created_at)
  order_items (id, order_id FK→orders, product_id FK→products, qty, price)
  products (id, name, price, stock, category_id FK→categories)
```

### Step 2: Design SQL DDL for each table

For each Aurora table, create a SQL file in `.infra-migration/schema/`:

```sql
-- schema/users.sql
CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(255) UNIQUE NOT NULL,
  name VARCHAR(255) NOT NULL,
  avatar_url TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_users_email ON users(email);
```

### Step 3: Map access patterns to SQL

For EACH access pattern documented in `dynamodb-tables.md`, write the equivalent SQL:

```markdown
## Access Pattern Mapping

| DynamoDB operation | SQL equivalent | Index needed? |
|---|---|---|
| Query PK=userId | `SELECT * FROM users WHERE id = $1` | PK (automatic) |
| Query PK=userId, SK begins_with("order#") | `SELECT * FROM orders WHERE user_id = $1 ORDER BY created_at DESC` | idx_orders_user_id |
| Query GSI1 PK=status SK=createdAt | `SELECT * FROM orders WHERE status = $1 ORDER BY created_at DESC` | idx_orders_status_created |
| Put PK=userId SK=order#{id} | `INSERT INTO orders (user_id, ...) VALUES ($1, ...)` | N/A |
| Update SET status = :s | `UPDATE orders SET status = $1, updated_at = NOW() WHERE id = $2` | N/A |
| TransactWrite [order + items] | `BEGIN; INSERT INTO orders ...; INSERT INTO order_items ...; COMMIT;` | N/A |
```

### Step 4: Design ORM models

Based on the project's likely ORM (Prisma for Remix), create model definitions:

```prisma
// schema/prisma-schema.prisma (reference, not final)
model User {
  id        String   @id @default(uuid())
  email     String   @unique
  name      String
  orders    Order[]
  createdAt DateTime @default(now())
  updatedAt DateTime @updatedAt
}

model Order {
  id        String      @id @default(uuid())
  userId    String
  user      User        @relation(fields: [userId], references: [id])
  items     OrderItem[]
  total     Decimal
  status    OrderStatus
  createdAt DateTime    @default(now())
}
```

### Step 5: Data migration strategy

Document how data will move from DynamoDB to Aurora:

```markdown
## Data Migration Strategy

### Approach: Dual-write → Backfill → Cutover

1. **Dual-write phase**: New code writes to both DynamoDB and Aurora
2. **Backfill**: Script reads all DynamoDB items, transforms, inserts into Aurora
3. **Verify**: Compare record counts and checksums
4. **Cutover**: Switch reads from DynamoDB to Aurora
5. **Cleanup**: Remove DynamoDB write path

### Migration script per table
- `scripts/migrate-users.ts` — scan DynamoDB users → INSERT into Aurora users
- `scripts/migrate-orders.ts` — scan DynamoDB orders → INSERT into Aurora orders + order_items
- `scripts/verify-migration.ts` — count + checksum comparison

### Data transformation rules
| DynamoDB field | Aurora field | Transform |
|---|---|---|
| PK (USER#123) | id (123) | Strip prefix |
| SK (ORDER#456) | id (456) | Strip prefix |
| createdAt (epoch ms) | created_at (timestamptz) | `new Date(epoch)` |
| nested JSON | separate table rows | Flatten + FK |
```

### Step 6: Output

1. `schema/*.sql` — DDL for each table
2. `mapping/schema-mapping.md` — full mapping document (patterns, ORM, migration strategy)
3. Update config: `"status": "phase-5"`

## RULES

- **Every DynamoDB access pattern must have a SQL equivalent** — if one is missing, the app will break
- **Indexes for every frequent query** — don't rely on sequential scans
- **Preserve data types carefully** — DynamoDB numbers are arbitrary precision; PostgreSQL has specific types
- **Handle NULL differences** — DynamoDB omits absent fields; SQL has explicit NULL
- **Foreign keys enforce integrity** — DynamoDB has none; design Aurora FKs carefully
- **Human reviews schema** — present the complete schema and ask user to confirm before Phase 5
- **Note performance risks** — DynamoDB queries are O(1); some SQL queries may need optimization
