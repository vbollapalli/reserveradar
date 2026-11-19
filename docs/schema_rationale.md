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

## 4. Schema design (in progress)

Entities decided so far:
- `associations`
- `people` + `board_memberships` (matching logic per §2)
- `vendors` + `association_vendors` (cleaning/dedup rationale TBD)

Still open: current-board derivation (derived at query time vs. stored), money/date type choices for the messy financial and date fields, and primary key strategy (natural `hoa_code` vs. surrogate key).
