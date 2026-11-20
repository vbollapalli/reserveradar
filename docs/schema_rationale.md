# Schema Design & Data Cleaning Rationale

Summit Ridge Community Management DataHub — Tasks 1 & 2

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

**Person IDs are append-safe, within a documented limit.** The loading script never truncates `people` — each resolved person is looked up by exact `(full_name, email)` match against what's already stored; an existing match reuses its `id`, and only a genuinely new person gets a freshly assigned one (verified: re-running unchanged data reuses all 50 existing ids with zero new inserts; appending a new board member gets them `id = 51`, continuing the sequence rather than restarting it). `board_memberships` is fully rebuilt each run, which is cheap and sidesteps having to diff membership changes.

The limitation: this does not re-evaluate a prior flag/merge decision if new corroborating evidence arrives later. For example, if a future row gave Reese Patel's SR-03 appearance a matching email, the current logic would still treat her SR-01 and SR-03 records as the two already-separate people stored from this run, rather than retroactively merging them — doing that would require the matching logic to reconsider existing `people` rows, not just the current CSV's rows. Treated here as an accepted scope boundary, not an oversight.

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

## 4. Financial pattern analysis (`hoas_export.csv`)

**Economies of scale, almost suspiciously clean.** Annual dues-per-unit (`monthly_dues × 12 / unit_count`) and reserve-per-unit (`reserve_balance / unit_count`) were computed for the 8 associations with complete data, sorted by size:

| Association | Units | Annual dues/unit | Reserve/unit |
|---|---|---|---|
| SR-08 | 28 | $94.29 | $1,571 |
| SR-05 | 36 | $85.00 | $1,700 |
| SR-11 | 40 | $82.50 | $2,200 |
| SR-01 | 48 | $71.25 | $2,969 |
| SR-12 | 66 | $64.55 | $3,052 |
| SR-07 | 94 | $49.79 | $4,031 |
| SR-04 | 120 | $41.50 | $4,267 |
| SR-10 | 140 | $39.43 | $4,930 |

Dues-per-unit decreases monotonically as size increases; reserve-per-unit increases monotonically as size increases — with zero exceptions across all 8 rows. That's a real-world-plausible pattern (fixed costs spread over more units; more units' worth of contributions accumulating reserves over time), but a relationship this clean, with no noise anywhere, suggests the figures were likely generated with `unit_count` as an underlying driver rather than independently per association. Practical implication: comparing an association's reserve against the *portfolio average* would be misleading — comparing against similarly-*sized* peers is the fairer baseline, since size alone explains most of the variance.

**Fiscal year end: a minority quarterly pattern.** 8 of 12 associations run a December (calendar-year) fiscal year. The 3 that don't — SR-04 (June), SR-08 (March), SR-10 (September) — are each exactly one quarter apart from December and from each other (the four standard calendar-quarter-close months). Minor, but tidy enough to probably not be noise — plausibly associations that retained a prior management company's fiscal calendar.

**The "no reserve study" flag isn't one story — it's two.** SR-03, SR-06, and SR-09 all lack a reserve study, but they're not equally distressed:
- **SR-03** — unit count, dues, every other field look completely normal. The *only* gap is the missing study/balance. Reads as administratively incomplete, not financially troubled.
- **SR-06** — broken across nearly every field (no unit count, a suspicious `$0` dues figure, `TBD` reserve). The most compromised record in the portfolio.
- **SR-09** — already identified (§3) as a triple-signal case: no study, an incomplete board, and the sparsest election history of any association. The most *persistently under-managed* association, not just financially incomplete.

Treating all three identically in the one-pager's "areas to watch" section would flatten a real distinction worth preserving.

**A visual cross-check on SR-02's missing `unit_count`.** SR-02 is missing `unit_count`, but both `monthly_dues` ($310) and `reserve_balance` ($98,750) are known. Fitting a quadratic regression of dues and reserve balance against unit count for the 8 associations where all three are known, then solving each fit for SR-02's actual dues and reserve values, gives two independent estimates:

![Estimating SR-02's missing unit count](unit_count_estimate.png)

- From `monthly_dues`: ~55 units
- From `reserve_balance`: ~42 units

The two don't agree exactly, but they land in the same general range (low-to-mid-size association, well below the portfolio's largest), which is a reasonable cross-check given only 8 data points to fit against. **This estimate is analysis only — `unit_count` stays `NULL` in the actual database for SR-02.** Writing a derived number into the table in place of a real one would misrepresent a guess as recorded fact; the value belongs in this write-up as supporting commentary, not in the schema as data.

## 5. Missing-value handling commitment (Task 2)

`reserve_balance` and `last_reserve_study` carry two different placeholder spellings for "unknown" (`N/A`, `TBD`) plus genuine blanks. All three convert to `NULL` during cleaning — but each conversion is printed/logged during the ETL run (which association, which field, which original placeholder value), not silently absorbed. This mirrors the board_members cleaning approach: missing data is normalized, but never disappears without a visible trace.

## 6. Vendor data findings (`vendors_intake.csv`)

Ran a programmatic EDA (grouping by normalized phone, normalized email, exact name, and pairwise fuzzy name similarity) rather than relying on a manual read. Findings:

- **All 3 duplicate vendor groups are confirmed by two independent signals that perfectly agree**: normalized phone and normalized email converge on the exact same clusters (Bright Path Landscaping ×3, Coastline Plumbing ×2, Reliable Electric/Electrical Services ×2). Fuzzy name-similarity scoring corroborates 2 of the 3 (0.92 and 0.76 respectively) — the third (Coastline) is an exact name match already.
- **Post-dedup, the portfolio has exactly 10 real vendor companies, each covering a different trade** — zero redundancy. No trade category currently has a backup vendor on file; if the sole plumber or electrician becomes unavailable, there's no alternate option recorded.
- **The "prospect" count refines from 5 to 4 once the merge is applied.** Reliable Electrical Services looks like a prospect in isolation (blank `serves_hoa_codes`), but it's the same company as Reliable Electric, which does serve SR-01 — matching exactly the "check after merging, not per-row" trap flagged earlier.
- **Only 5 of 12 associations have any vendor relationship recorded at all** (SR-01, 04, 07, 10, 12). The other 7 appear nowhere in this file — either a real operational gap or an incomplete intake export, consistent with the "ungoverned, form-by-form vendor process" story.
- `service_area` only ever references the same 4 towns already known from `hoas_export.csv` — vendors operate in the same tight geography as the associations, no surprises there.

## 7. Schema design — finalized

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

## 8. New findings from building the live one-pager (Task 3)

Building `get_association_profile()` — the single Postgres function the Task 3 app reads from — surfaced findings that the static CSV analysis in §3–§4 didn't, because it required resolving "current" against the literal clock rather than a snapshot.

**"Current board" measured against today, not the dataset's own last cycle, reveals a bigger governance gap than §3 found.** §3's board-composition table was built from which election cycles an association appears in at all — a static view. The live function instead asks "whose `term_end` is `NULL` or still in the future, as of right now" — because a live DataHub should show who's actually serving today, not freeze at whatever moment the CSV was exported. Checked against every association:

| Association | Current board (of 5) |
|---|---|
| SR-01 | 1 |
| SR-02 | 0 |
| SR-03 | 2 |
| SR-04 | 2 |
| SR-05 | 1 |
| SR-06 | 1 |
| SR-07 | 3 |
| SR-08 | 2 |
| SR-09 | 2 |
| SR-10 | 1 |
| SR-11 | 2 |
| SR-12 | 2 |

**No association in the portfolio currently has a full 5-seat board.** This is a materially stronger finding than §3's "4 associations missing 2 fixed seats" — those 4 were missing seats *by design* (no Secretary/Member at Large were ever recorded); every other association is *also* short today, because a term ended and nothing was filed to replace it. The one-pager keeps both views rather than picking one: a `current_board` table (who's verifiably serving right now) and a separate `past_board` table (everyone whose term has lapsed, most recent first) — so a lapsed seat is visible as a gap rather than silently dropped once its `term_end` passes.

**Two new financial metrics, chosen to be self-contained rather than needing portfolio context to interpret:**
- `reserve_coverage_years` = `reserve_balance / (monthly_dues × 12)` — "years of dues banked." A raw reserve-per-unit dollar figure means little without seeing the rest of the portfolio next to it; this doesn't.
- `reserve_vs_peers` — a live linear regression of `reserve_balance` on `unit_count`, fit fresh on every query across every association with both fields known (via Postgres's built-in `regr_slope`/`regr_intercept` aggregates), reporting this association's actual reserve against what's expected for its size. This operationalizes the §4 finding that comparing an association's reserve against the *portfolio average* is misleading — "compare against similarly-sized peers" is now a literal, continuously-recomputed feature instead of a one-time chart.

**A caveat the second metric immediately surfaced: SR-10 computes to 125 years of reserve coverage.** The arithmetic is correct (`$690,250 / ($460 × 12)`) — this is not a bug. SR-10 sits at the extreme end of the economies-of-scale pattern flagged in §4 as "almost suspiciously clean": it's the portfolio's largest association (140 units), with the lowest dues-per-unit and among the highest reserve-per-unit. No real HOA reserve policy targets anything close to 125 years of coverage, so this extreme result reinforces §4's existing suspicion that the financial figures were generated formulaically from `unit_count` rather than measured independently per association. Extreme values of this metric should be read as a signal about the data's likely synthetic origin, not taken as a literal real-world funding assessment.

**A permissions lesson, not a data one.** RLS policies (§7's `associations`/`people`/`board_memberships`/`vendors` tables) restrict *which rows* a role can see, but a role still needs the underlying `GRANT SELECT` to query a table at all — the earlier migrations enabled RLS with public-read policies but never granted the privilege itself, so the live app's `anon` role was blocked until a follow-up migration added it. Worth noting because it's an easy gap to leave in a schema that otherwise looks fully locked down.
