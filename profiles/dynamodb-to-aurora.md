# Profile: DynamoDB → Aurora PostgreSQL

## What Changes

| Aspect | DynamoDB | Aurora PostgreSQL |
|---|---|---|
| Model | NoSQL (key-value / document) | Relational (SQL) |
| Schema | Schemaless (per-item) | Fixed schema (DDL) |
| Query | Key-based (PK + SK + GSI) | SQL (any column, JOINs) |
| Transactions | TransactWriteItems (25 items max) | Full ACID transactions |
| Joins | Not supported (denormalize) | Full JOIN support |
| Consistency | Eventually consistent (default) | Strong consistency |
| Scaling | Auto (on-demand or provisioned) | Instance-based (auto-scaling storage) |
| Cost | Per read/write unit | Per instance-hour |
| Indexes | GSI / LSI (max 20 GSI) | Unlimited B-tree indexes |
| Null handling | Attribute absent = not exists | Explicit NULL |
| Pricing | ~$1.25/million writes, $0.25/million reads | ~$0.10/hour (db.t3.medium) |

## Schema Normalization Guide

### Single-table design → Relational tables

DynamoDB single-table:
```
PK              SK                  Attributes
USER#123        PROFILE             {name, email, avatar}
USER#123        ORDER#456           {total, status, items: [...]}
USER#123        ORDER#456#ITEM#1    {productId, qty, price}
PRODUCT#789     PRODUCT#789         {name, price, stock, categoryId}
```

Aurora normalized:
```sql
-- Users (from PROFILE entities)
CREATE TABLE users (
  id UUID PRIMARY KEY,
  name VARCHAR(255),
  email VARCHAR(255) UNIQUE,
  avatar_url TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Orders (from ORDER entities)
CREATE TABLE orders (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users(id),
  total DECIMAL(10,2),
  status VARCHAR(50),
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Order items (from ORDER#ITEM entities)
CREATE TABLE order_items (
  id UUID PRIMARY KEY,
  order_id UUID REFERENCES orders(id) ON DELETE CASCADE,
  product_id UUID REFERENCES products(id),
  quantity INT,
  price DECIMAL(10,2)
);

-- Products (from PRODUCT entities)
CREATE TABLE products (
  id UUID PRIMARY KEY,
  name VARCHAR(255),
  price DECIMAL(10,2),
  stock INT,
  category_id UUID REFERENCES categories(id)
);
```

### Key transformation rules

| DynamoDB | Aurora | Notes |
|---|---|---|
| PK `PREFIX#id` | `id` column (UUID or INT) | Strip prefix during migration |
| SK `PREFIX#id` | Foreign key or compound key | Becomes FK relationship |
| SK `begins_with()` | `WHERE ... AND type = ...` | Filter by column instead |
| GSI on attribute | SQL index on column | CREATE INDEX |
| Nested JSON attribute | Separate table OR JSONB column | Normalize if queried, JSONB if not |
| Set type (SS, NS) | Array column or junction table | PostgreSQL ARRAY or M:N table |
| Map type | JSONB column or separate table | Depends on query needs |
| TTL attribute | `expires_at` column + cron cleanup | No auto-delete in PostgreSQL |
| Epoch timestamps | TIMESTAMPTZ | `to_timestamp(epoch_ms / 1000)` |

### Query transformation

| DynamoDB | SQL |
|---|---|
| `GetItem(PK, SK)` | `SELECT * FROM table WHERE id = $1` |
| `Query(PK = x)` | `SELECT * FROM table WHERE fk_column = $1` |
| `Query(PK = x, SK begins_with y)` | `SELECT * FROM table WHERE fk = $1 AND type LIKE $2%` |
| `Query(GSI, PK = x)` | `SELECT * FROM table WHERE indexed_column = $1` |
| `Scan(FilterExpression)` | `SELECT * FROM table WHERE condition` (use index!) |
| `PutItem` | `INSERT INTO table (...) VALUES (...)` |
| `UpdateItem SET` | `UPDATE table SET ... WHERE id = $1` |
| `DeleteItem` | `DELETE FROM table WHERE id = $1` |
| `TransactWriteItems` | `BEGIN; ...; COMMIT;` |
| `BatchGetItem` | `SELECT * FROM table WHERE id IN ($1, $2, ...)` |
| `BatchWriteItem` | `INSERT INTO table VALUES (...), (...), (...)` |

### Connection management

DynamoDB: stateless HTTP API, no connection pool needed
Aurora: connection-based protocol, MUST use connection pooling

```
Options:
1. Prisma connection pool (built-in, connection_limit in schema)
2. PgBouncer sidecar (ECS task with 2 containers)
3. RDS Proxy (AWS managed, ~$10/month)

Recommendation: Start with Prisma pool (simplest), add RDS Proxy if hitting limits.
```

### Data migration approach

```
Phase A: Dual-write (new code writes to both DynamoDB + Aurora)
  - Risk: temporary write amplification
  - Duration: until backfill complete

Phase B: Backfill (scan DynamoDB → insert into Aurora)
  - Use DynamoDB Scan with pagination
  - Transform each item → SQL INSERT
  - Batch size: 25-100 items per transaction
  - Rate limit: respect DynamoDB RCU limits

Phase C: Verify (compare counts + checksums)
  - Row count per table
  - Checksum on key fields
  - Sample 100 random records, compare field-by-field

Phase D: Cutover (switch reads from DynamoDB → Aurora)
  - Feature flag or environment variable
  - Monitor error rates for 24h
  - Keep DynamoDB as fallback for 1 week

Phase E: Cleanup (remove DynamoDB write path)
  - Only after 1 week of stable Aurora reads
  - Keep DynamoDB tables archived for 30 days
```

## What to Watch Out For

1. **DynamoDB is eventually consistent by default** — Aurora is strongly consistent. Some code may rely on eventual consistency behavior (read-after-write returning stale data). Test carefully.

2. **DynamoDB auto-scales infinitely** — Aurora has instance limits. Monitor query performance and connection count.

3. **DynamoDB has no JOINs** — code may have "join in application" patterns (multiple queries + merge in code). Replace with SQL JOINs.

4. **DynamoDB costs per operation** — Aurora costs per time. High-traffic apps become cheaper on Aurora; low-traffic apps become more expensive.

5. **DynamoDB TTL** — items auto-delete after expiry. PostgreSQL does not. Add a cleanup cron job or use `pg_cron`.

6. **DynamoDB Streams** — if used for CDC (change data capture), replace with PostgreSQL triggers, LISTEN/NOTIFY, or logical replication.
