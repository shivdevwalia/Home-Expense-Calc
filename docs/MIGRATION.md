# Safe V2 import and rollback

`python -m app.migrate_v2 <source.sqlite>` defaults to a read-only dry run. The SQLite URI includes `mode=ro`, enables `query_only`, and reads accounts/households in one snapshot. No source migrations or writes are performed. Reports omit password hashes, email addresses and record contents; financial aggregate totals remain private and the output directory is Git-ignored.

## Validation

Checks cover normalized duplicate emails, legacy scrypt format, dates/months, exact Decimal conversion, duplicate monthly expenses/salary records, orphan attendance/advances/staff obligations, positive advances, payment timestamps, and avatar validity. Unknown observed expense subcategories/staff roles are preserved in the target catalog. Paid obligations without a timestamp and multiple monthly rows for one identity are rejected for explicit reconciliation; no guessed dates or silent merges.

The report currently summarizes validation categories rather than echoing private malformed values. Inspect a backup privately if a source account fails. Additional legacy layouts require a separate adapter; hxcal.com's schema has not been inspected and is unsupported by this importer.

## Apply safeguards

Only `--apply` writes destination records. The CLI restricts applies to localhost/127.0.0.1 and a database name ending `_v3`. Existing destination accounts are never overwritten or merged. Source IDs map deterministically with UUIDv5 into normalized IDs; the private `import.v2` audit event stores the source-ID mapping and snapshot digest. All users in a batch import in one destination transaction. Each period's ordinary-plus-active-salary total and unpaid obligations are reconciled before commit. On failure, the destination transaction rolls back and a sanitized report is written.

Sessions/recovery tokens/local mail messages are not migrated. Users log in with their original password, verified using the standard legacy scrypt parameters and salt encoding, then receive an Argon2id hash. The new hash is never derived from the old hash alone. Existing V2 running sessions are unaffected because V2 is untouched.

The importer is intentionally conservative: importing the same destination account again is refused rather than treating an updated source as permission to replace V3 edits. Plan later incremental sync separately. Advances remain all-time, salary history remains period-based, and original obligations keep original amounts. Deleted V2 records cannot be reconstructed from information no longer present in SQLite.

## Rollback

Keep V2 unchanged and use its original launcher/4173 if V3 must be abandoned. Back up destination PostgreSQL before any real import. Do not run Alembic downgrade or truncate/drop commands on an occupied database as a rollback shortcut. A batch-specific reversal must be designed and explicitly approved, especially after V3 users have edited imported records. The current tool does not automatically delete imported users or financial data.

The implementation-time check of the actual local V2 source was **dry-run only**. Synthetic fixture imports and source-file hash preservation are integration-tested; this does not mean actual V2 data has been imported into the running V3 database.
