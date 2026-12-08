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


## SIFO Super Chat compatibility profile

SIFO has two distinct SQLite stores; identify which one a task concerns before writing SQL.

- Application/knowledge data is in BASE_DIR/brain.db and is opened by brain_app/services.py::get_db(). That helper enables WAL, busy timeout, foreign keys and sqlite-vec; the code also maintains FTS/vector indexes and application schema migrations.
- Django framework/authentication/session data uses the Django database configured in core_project/settings.py (currently a separate SQLite db.sqlite3). Do not assume application tables live in Django's ORM database.
- Use get_db() and the established service/orchestrator functions for existing application tables. Use Django ORM/migrations for Django-managed auth/session/application models only where the project already uses them. Do not create a third database or migrate to PostgreSQL/MySQL as a routine change.
- Preserve the note identity and vault contracts described in ORCHESTRATOR.md. Markdown/files under vaults/ are durable sources; SQLite is a runtime index/snapshot. Do not edit live DB files directly or commit DB/WAL/SHM files or private vault data.
- Parameterize every value, keep transactions short, close connections, and never hold DB locks during network/provider/LLM calls. Schema changes must be additive or have an explicit backup/rollback/rebuild plan, especially for FTS5/sqlite-vec dimensions.
- Test migrations and queries with isolated temporary DBs and the repository's tests. Never run destructive DDL/DML against a user's live brain.db or db.sqlite3 without explicit scope and a verified backup.
- PostgreSQL/MySQL guidance in the general curriculum is comparative knowledge only; SIFO's current checked-in app data store is SQLite.
