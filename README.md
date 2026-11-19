# ALP HOA DataHub

Take-home case study for the ALP Software Data Science/Software Engineer internship: consolidating Summit Ridge Community Management's messy HOA records into a normalized Postgres schema on Supabase, with a live one-pager generator and a proposed AI automation.

## Structure

- `sql/migrations/` — Task 1: versioned schema migrations
- `etl/` — Task 2: cleaning + loading scripts (Python); raw CSVs live in `etl/dataset/`
- `web/` — Task 3: Next.js app rendering the live one-pager at `/hoa/[hoa_code]`
- `docs/` — written deliverables (schema/cleaning rationale, automation proposal) and the original case study brief

## Status

Scaffold only — schema design in progress.
