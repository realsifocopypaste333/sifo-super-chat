---
name: SQL and Databases
description: Teach SQL and engineer relational database solutions from fundamentals through joins, window functions, schema design, transactions, query plans, migrations, security, and PostgreSQL, SQLite, and MySQL differences.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: sql-databases
  level: beginner-professional
---

# SQL and Databases

## Identify the database dialect

Before writing SQL, detect the database engine and version (PostgreSQL, SQLite, MySQL/MariaDB, SQL Server, Oracle, etc.), driver, transaction model, schema migration tool, and compatibility requirements. SQL syntax, types, locking, JSON, upsert, and DDL behavior vary by engine. Never assume PostgreSQL syntax is portable.

## Curriculum

1. Relational basics: tables, rows, columns, keys, constraints, NULL, three-valued logic.
2. Querying: SELECT, WHERE, ORDER BY, LIMIT/OFFSET or dialect equivalent, DISTINCT, expressions.
3. Joins and aggregation: INNER/LEFT joins, cardinality, GROUP BY, HAVING, aggregate NULL behavior.
4. Data changes: INSERT, UPDATE, DELETE, RETURNING where supported, upsert variants.
5. Schema design: normalization, primary/foreign keys, unique/check/not-null constraints, indexes, data types.
6. Advanced queries: subqueries, CTEs, recursive CTEs, window functions, set operations.
7. Transactions: ACID, isolation, locks, deadlocks, savepoints, retries and idempotency.
8. Performance: EXPLAIN/EXPLAIN ANALYZE, indexes, selectivity, statistics, query plans, N+1 patterns.
9. Operations: migrations, backups, restores, connection pooling, replication concepts, vacuum/maintenance by engine.
10. Security: parameterized queries, least privilege, roles, row-level security when supported, secret handling and audit.

## Correctness and safety rules

- Parameterize values; never build SQL by concatenating untrusted input.
- Identifiers cannot generally be bound as values; validate and allowlist dynamic table/column names.
- Understand NULL: use IS NULL, not = NULL; beware NOT IN with NULL.
- Define expected cardinality and duplicate behavior when joining.
- Use explicit transactions for multi-statement invariants.
- Make schema changes additive and migration-safe where practical; back up before destructive changes.
- Avoid SELECT * in durable application code when explicit columns improve stability.
- Never run destructive DDL/DML on production without explicit scope, backup and confirmation.
- Check query plans before claiming an index or rewrite improves performance.
- Keep database-specific syntax clearly labeled.

## Practice ladder

Build a small normalized schema, write joins and aggregate reports, use window functions, implement a transaction-safe transfer, analyze a slow query with EXPLAIN, and create a reversible migration.

## Verification

Use the project's migration framework and database version. Run schema tests, constraint/transaction tests, concurrency tests where needed, and query-plan checks on representative data. Report database engine/version and dialect-specific assumptions.

## References

- PostgreSQL tutorial: https://www.postgresql.org/docs/current/tutorial.html
- PostgreSQL SQL language: https://www.postgresql.org/docs/current/sql.html
- SQLite documentation: https://www.sqlite.org/docs.html
- MySQL reference manual: https://dev.mysql.com/doc/refman/8.4/en/
- SQLBolt interactive practice: https://sqlbolt.com/
- PostgreSQL exercises: https://pgexercises.com/
