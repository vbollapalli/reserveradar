# ReserveRadar

A data consolidation and reporting platform for a portfolio of HOA (homeowners association) properties. It normalizes messy, inconsistent source data into a relational Postgres schema, then serves a live, auto-regenerating report for each property with an AI-generated risk summary.

## What it does

- Cleans and deduplicates records from inconsistent source data (mixed currency/date formats, duplicate entities under different names) using union-find clustering and evidence-based identity resolution rather than blanket assumptions
- Loads data through an idempotent ETL pipeline, safe to re-run without creating duplicates
- Models a normalized relational schema (Postgres/Supabase) with proper constraints, foreign keys, and row-level security
- Serves a live one-page report per property through a single Postgres RPC function, including a cross-portfolio linear regression (peer benchmarking) computed fresh on every request
- Generates a natural-language risk summary per report with the Claude API, grounded strictly in pre-computed structured facts rather than free-form model output

## Tech stack

- **Database**: PostgreSQL (Supabase), Row-Level Security, SQL functions/RPC, regression aggregates
- **ETL**: Python, pandas, psycopg2
- **Web app**: Next.js (App Router), TypeScript, Tailwind CSS
- **AI**: Claude API (Anthropic)
- **Deployment**: Vercel

## Structure

- `sql/migrations/` — versioned schema migrations
- `etl/` — Python data-cleaning and loading scripts
- `web/` — Next.js app serving the live reports
- `docs/` — schema design and cleaning rationale, written up in full
