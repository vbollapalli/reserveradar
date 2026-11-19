# Schema & Cleaning Rationale — Working Draft

This is a living draft, built up as design decisions are made. It will be converted to the final Word doc deliverable once the schema and cleaning steps are finalized.

## 1. Business context (read from the data, not just the brief)

- Summit Ridge Community Management manages 12 associations (SR-01–SR-12), ~870 units total, across just 4 towns (Riverton, Lakeside, Bay Harbor, Greenvale) — a small, regional HOA manager, not a national operation.
- Financial health is uneven across the portfolio: reserve-per-unit varies widely between otherwise-similar associations, 3 of 12 (25%) have no reserve study on file, and one association (SR-06, Stonebridge Commons) has no usable financial data at all ($0 dues, `TBD` reserve, blank reserve-study fields across the board).
- The vendor roster shows the signature of an ungoverned, form-by-form onboarding process: repeated near-duplicate submissions from the same companies (different name suffixes, phone formatting, or partial `serves_hoa_codes` lists), several vendors sitting as unmatched prospects, and inconsistent certificate-of-insurance (COI) tracking.

## 2. Board member identity resolution

`board_members.csv` provides no stable person identifier — only `full_name` and `email`, and email is missing on roughly 1 in 5 rows. 5 full names repeat across *different* associations. Each was tested against two signals: whether `email` matches on both appearances, and whether the term dates could represent sequential ("moved from one board to another") service without conflict.

**Finding:** none of the 5 cases show clean, non-conflicting sequential dates — every one shows either outright overlap or unresolvable ambiguity (an open-ended `term_end`). Only 2 of the 5 have a corroborating email match.

**Decision — tiered-evidence matching, not a blanket name-match rule:**
- **Email matches on both appearances → merge as one person.** Confirmed: Riley Cole (SR-03 & SR-11), Avery Cole (SR-07 & SR-09).
- **Name match only, no corroborating email → do not merge.** Flagged as "possible same individual, unconfirmed" for human review rather than silently merged or silently treated as unrelated: Reese Patel (SR-01 & SR-03), Skyler Reyes (SR-02 & SR-04), Casey Brooks (SR-11 & SR-12).

**Why we didn't force "one person serves one association at a time":** Avery Cole's two confirmed memberships both start on the identical date (2023-07-01) at two different associations — there is no way to construct a "moved sequentially" interpretation from the data. Rather than invent an unjustifiable tie-break rule, the model allows genuine concurrent board service where the evidence (matching email) actually supports it.

**Recommendation for Summit Ridge:** capture a stable person identifier (or at minimum require email) at board-member intake, so future cross-association matching doesn't have to rely on name-matching heuristics at all.

## 3. Election calendar & governance findings

Every `term_start`/`term_end` value across the entire file resolves to exactly **6 distinct dates**, spaced roughly every 6 months from 2023-07-01 to 2026-01-01:

| Cycle | Date |
|---|---|
| C1 | 2023-07-01 |
| C2 | 2024-01-01 |
| C3 | 2024-06-15 |
| C4 | 2025-01-01 |
| C5 | 2025-07-01 |
| C6 | 2026-01-01 |

No association has a date outside this set. This indicates Summit Ridge runs a **single, centrally-administered election calendar across its entire portfolio**, rather than each association running an independent election process on its own schedule.

**Per-association board composition:**

| Association | Board size | Active cycles | Notes |
|---|---|---|---|
| SR-01 Maplewood Terrace | 3 | C1, C2 | Missing Secretary & Member at Large |
| SR-02 Cedar Hollow | 5 | C1–C4 | Full board |
| SR-03 Sunfield Villas | 5 | C1–C4 | Full board; Riley Cole here *and* at SR-11 (confirmed) |
| SR-04 Beacon Pointe | 5 | C1–C3 | Full board |
| SR-05 Orchard Glen | 5 | C1–C4 | Full board |
| SR-06 Stonebridge Commons | 5 | C1, C3, C4 | Full board, despite having no usable financial data |
| SR-07 Harborview Heights | 5 | C1, C2, C4 | Full board; Avery Cole here *and* at SR-09, both starting the exact same cycle (C1) |
| SR-08 Willow Creek Estates | 5 | C1, C3, C4 | Full board |
| SR-09 Pinecrest Gardens | 3 | C1, C3 | Missing Secretary & Member at Large; active in only 2 of 6 cycles |
| SR-10 Lantern Bay | 3 | C2, C3 | Missing Secretary & Member at Large; no record before C2 |
| SR-11 Aspen Ridge | 5 | C1–C3 | Full board |
| SR-12 Tidewater Townhomes | 3 | C3, C4 | Missing Secretary & Member at Large; no record before C3 |

**Pattern:** 4 of 12 associations (SR-01, SR-09, SR-10, SR-12) have only 3 board members instead of the standard 5 — and in every single case, the same two seats are missing (Secretary, Member at Large). That consistency across 4 independent associations makes this look like a real governance gap, not random incompleteness.

**Triangulated finding:** SR-09 (Pinecrest Gardens) is the most under-managed association in the portfolio by three independent signals at once — no reserve study on file, an incomplete board, and the sparsest election history of any association (active in only 2 of 6 company-wide cycles). This is a strong concrete example to carry into the one-pager's "areas to watch" section and into the Task 4 automation proposal.

## 4. Schema design — finalized

### Entities
- **`associations`** — one row per HOA. Primary key: `hoa_code` (natural key — see "Primary key strategy" below).
- **`people`** — one row per distinct person (identity-matching logic per §2). Primary key: `bigint identity`.
- **`board_memberships`** — one row per board term (person × association × role × term dates). Foreign keys to `people` and `associations`.
- **`vendors`** — one row per real company, post-dedup. Primary key: `bigint identity`.
- **`association_vendors`** — join table for the many-to-many vendor↔association relationship (a vendor can serve many associations, an association uses many vendors, some vendors serve none yet).

### Current board membership — derived, not stored
A board member is "current" if `term_end IS NULL` or `term_end` is on/after today, computed at query time rather than stored as a flag — avoids the flag silently going stale if nobody updates it after an election. All historical term rows are retained indefinitely rather than deleted: the dataset is small, and historical terms carry real analytical value (the entire election-calendar finding in §3 came from looking at past terms, not just current ones).

**Why blank `term_end` is treated as "currently serving," not "unknown":** this was tested against all 52 `board_members` rows rather than assumed outright. Two patterns held consistently across the full dataset:
1. Whenever `term_end` *is* populated, it is always one of the six master election-calendar dates identified in §3 — never a stray or partial value — consistent with someone deliberately recording an end only once one is actually decided, not inconsistently forgetting to fill in a field.
2. Blank `term_end` rows are not concentrated only among recently-started terms — several trace back to the earliest recorded cycle (C1, 2023-07-01) and remain blank roughly 2.5 years later, which rules out "hasn't happened yet" as the sole explanation.

Together, this is more consistent with "no end has been set because this appointment is open-ended" (normal for continuity roles like Treasurer/President under many real HOA bylaws) than with inconsistent data entry. This is still a stated assumption, not a fact the data proves outright, and is flagged here accordingly — but it is also the only interpretation under which a "current board" feature works at all: treating blanks as unknown-and-excluded would leave several associations showing implausibly sparse boards, since a meaningful share of legitimately active members have open-ended terms.

### Field type decisions
- **`monthly_dues`, `reserve_balance`** → `numeric`, never `float` — money requires exact decimal arithmetic; floats introduce rounding error.
- **`state`** → `text`/`char(2)` with a `CHECK` constraint against a fixed list of valid state codes. A full lookup table was considered and rejected as overkill for a 2-letter code; unconstrained free text was rejected because it allows the exact messiness we're cleaning up in Task 2 (`CA`/`Calif.`/`California`/`ca`) to re-enter later.
- **`fiscal_year_end`** → `smallint` with `CHECK (fiscal_year_end BETWEEN 1 AND 12)`. This field represents a recurring month, not a calendar date, so storing it as `date` would require fabricating a meaningless year. An enum of month names was considered and rejected — it adds ceremony (fixed declaration order, more friction to alter later) without adding correctness beyond what the `CHECK` constraint already guarantees; a human-readable month name, where needed, is computed at query/display time instead of stored.
- **`last_reserve_study`** → `date`. One source row (`04/2022`) gives only month and year, no day; the missing day defaults to the 1st of the month. This is an explicit, documented assumption, chosen for query simplicity over the alternative (storing year/month separately when day is unknown), which would be more literally honest about what's known but more awkward to query consistently.
- **`has_reserve_study`** → `boolean NOT NULL` (every source row has a value).
- **`coi_on_file`** (vendors) → `boolean`, nullable. Blank in the source means "never recorded," which is meaningfully different from a confirmed `No` — a vendor actively doing work with no insurance on file is a real compliance risk, while a vendor nobody has asked yet is a data-collection gap, not a risk signal. Collapsing both to `false` would make a genuine compliance gap indistinguishable from one nobody's looked into.

### Primary key strategy
- **`associations.hoa_code`** — natural primary key. It is already unique and stable in the source data, is more readable in queries than an opaque surrogate, and none of the usual reasons to prefer a surrogate key apply here (no public API exposing these IDs for enumeration, no multi-system/offline generation scenario, no auth/multi-tenant layer in this project).
- **`people.id`, `vendors.id`** → `bigint identity` (auto-incrementing). Neither entity has a natural key in the source data — board members have no person ID, and vendor names/phones are exactly the messy fields being deduplicated, so they can't double as identity. UUIDs were considered (Supabase's own conventions lean toward them) and rejected here, since none of their actual advantages (non-enumerability, collision-free generation across independent systems) apply to a project this size with no public-facing ID exposure.
