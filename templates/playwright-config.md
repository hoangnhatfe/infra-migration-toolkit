# Playwright Test Structure for Infrastructure Migration

## Directory Layout

```
tests/e2e/migration/
├── baseline/                  ← Phase 2: tests against CURRENT system (pre-migration)
│   ├── health.spec.ts         ←   API health check, basic connectivity
│   ├── auth.spec.ts           ←   Login, logout, session, unauthorized access
│   ├── {module}.spec.ts       ←   CRUD operations per module
│   └── navigation.spec.ts    ←   Key page loads, route resolution
│
├── modules/                   ← Phase 7: per-module migration tests
│   ├── {module}-aurora.spec.ts    ←  DB query rewrite verification
│   └── {module}-ui.spec.ts        ←  UI still works after data layer change
│
├── infra/                     ← Phase 7: infrastructure-level tests
│   ├── ecs-health.spec.ts     ←   ECS container health, startup
│   ├── alb-routing.spec.ts    ←   ALB routes resolve correctly
│   └── aurora-connection.spec.ts  ← DB connectivity, basic queries
│
└── parity/                    ← Phase 8: old vs new comparison
    └── api-parity.spec.ts     ←   Same request to old + new, compare responses
```

## Playwright Config (playwright.config.ts)

```typescript
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e/migration',
  timeout: 30000,
  retries: 1,
  use: {
    baseURL: process.env.BASE_URL || 'http://localhost:3000',
    extraHTTPHeaders: {
      'Accept': 'application/json',
    },
  },
  projects: [
    {
      name: 'baseline',
      testDir: './tests/e2e/migration/baseline',
    },
    {
      name: 'modules',
      testDir: './tests/e2e/migration/modules',
    },
    {
      name: 'infra',
      testDir: './tests/e2e/migration/infra',
    },
    {
      name: 'parity',
      testDir: './tests/e2e/migration/parity',
    },
  ],
});
```

## Test Conventions

### Naming
- `{module}.spec.ts` for baseline tests
- `{module}-aurora.spec.ts` for post-migration DB tests
- `{module}-ui.spec.ts` for UI regression tests
- `{component}.spec.ts` for infra tests

### Test structure
```typescript
import { test, expect } from '@playwright/test';

test.describe('{Module} — {migration context}', () => {
  test('{action} {expected result}', async ({ request }) => {
    // API test
  });

  test('{action} {expected result}', async ({ page }) => {
    // UI test
  });
});
```

### When to write which type

| Task type | Test file location | Test focus |
|---|---|---|
| DB schema creation | `infra/aurora-connection.spec.ts` | Connection works, tables exist |
| Module query rewrite | `modules/{module}-aurora.spec.ts` | CRUD works with new queries |
| UI data display | `modules/{module}-ui.spec.ts` | Pages load, data renders |
| Dockerfile / ECS | `infra/ecs-health.spec.ts` | Container starts, health check passes |
| ALB routing | `infra/alb-routing.spec.ts` | Routes resolve to correct service |
| Data migration | `parity/api-parity.spec.ts` | Same request → same data on old vs new |

### Running tests

```bash
# Run all baseline tests
npx playwright test --project=baseline

# Run module tests
npx playwright test --project=modules

# Run infra tests
npx playwright test --project=infra

# Run against a specific URL
BASE_URL=https://staging.example.com npx playwright test

# Run a specific test file
npx playwright test tests/e2e/migration/modules/orders-aurora.spec.ts

# Run with UI (headed mode for debugging)
npx playwright test --headed

# Generate HTML report
npx playwright test --reporter=html
npx playwright show-report
```

### Parity testing (old vs new)

```typescript
// tests/e2e/migration/parity/api-parity.spec.ts
import { test, expect } from '@playwright/test';

const OLD_BASE = process.env.OLD_BASE_URL || 'http://localhost:3000';
const NEW_BASE = process.env.NEW_BASE_URL || 'http://localhost:3001';

const endpoints = [
  { method: 'GET', path: '/api/users' },
  { method: 'GET', path: '/api/orders' },
  { method: 'GET', path: '/api/products' },
];

for (const ep of endpoints) {
  test(`parity: ${ep.method} ${ep.path}`, async ({ request }) => {
    const oldRes = await request.fetch(`${OLD_BASE}${ep.path}`);
    const newRes = await request.fetch(`${NEW_BASE}${ep.path}`);

    expect(newRes.status()).toBe(oldRes.status());

    const oldData = await oldRes.json();
    const newData = await newRes.json();

    // Compare structure (field names)
    expect(Object.keys(newData).sort()).toEqual(Object.keys(oldData).sort());

    // Compare data count (for lists)
    if (Array.isArray(oldData) && Array.isArray(newData)) {
      expect(newData.length).toBe(oldData.length);
    }
  });
}
```

## Rules

- **Baseline tests are sacred** — never modify them to make a failing migration pass. Fix the code instead.
- **Every task adds at least 1 test** — no MR without a corresponding test
- **Tests run in CI** — add Playwright to GitLab CI pipeline
- **Use `request` for API tests, `page` for UI tests** — don't mix in the same test
- **Keep tests independent** — no test should depend on another test's state
- **Use `BASE_URL` env var** — same tests run against local, staging, and production
