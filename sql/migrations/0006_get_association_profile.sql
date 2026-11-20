-- Task 3: single RPC the Next.js app calls for everything one hoa_code needs.
-- Returns one jsonb blob (not a table/set) -- the shape is fixed and nested,
-- not row-like, so a scalar jsonb return is the natural fit for .rpc().
--
-- Default SECURITY INVOKER (no "security definer" below): the function runs
-- as whatever role calls it, so it's bound by the same public-read RLS
-- policies already on associations/people/board_memberships/vendors --
-- no new privilege surface introduced.
--
-- Design split: this function computes DATA facts (ratios, a live peer
-- regression, which roles are missing) -- things with one correct answer.
-- It deliberately does NOT decide "is this bad" (e.g. what counts as a
-- "stale" reserve study, or a "low" coverage ratio) -- those are judgment
-- calls/thresholds, which belong in the frontend/LLM-prompt layer, not
-- baked into the data layer. Nulls/empty arrays are returned as-is for
-- the same reason -- "Not on file" is a display decision, not a data one.
create or replace function get_association_profile(p_hoa_code text)
returns jsonb
language sql
stable
as $$
    with standard_roles (role, rank) as (
        values
            ('President', 1),
            ('Vice President', 2),
            ('Treasurer', 3),
            ('Secretary', 4),
            ('Member at Large', 5)
    ),
    assoc as (
        select * from associations where hoa_code = p_hoa_code
    ),
    -- Current board only (same term_end rule used everywhere else in the
    -- schema): open-ended term (term_end is null) or a term not yet ended.
    -- Measured against literal current_date, not the dataset's own latest
    -- cycle -- "current" means serving right now, today, which is the
    -- whole point of a live DataHub: a lapsed, unrenewed seat should show
    -- as a real gap, not be hidden because nobody's re-filed it.
    current_board as (
        select bm.role, p.full_name, p.email, bm.term_start
        from board_memberships bm
        join people p on p.id = bm.person_id
        where bm.hoa_code = p_hoa_code
          and (bm.term_end is null or bm.term_end >= current_date)
    ),
    -- Every row NOT in current_board is a past term -- these two sets are
    -- exhaustive and mutually exclusive over board_memberships for this
    -- hoa_code, so nothing from the historical record goes unsurfaced.
    past_board as (
        select bm.role, p.full_name, p.email, bm.term_start, bm.term_end
        from board_memberships bm
        join people p on p.id = bm.person_id
        where bm.hoa_code = p_hoa_code
          and bm.term_end is not null
          and bm.term_end < current_date
    ),
    vendor_list as (
        select v.vendor_name, v.trade, v.phone, v.email
        from association_vendors av
        join vendors v on v.id = av.vendor_id
        where av.hoa_code = p_hoa_code
    ),
    -- Live linear fit of reserve_balance on unit_count across the WHOLE
    -- portfolio (every association with both fields known) -- the "compare
    -- against similarly-sized peers, not the portfolio average" baseline
    -- from the write-up's economies-of-scale finding, computed fresh on
    -- every call via Postgres's built-in regression aggregates rather than
    -- a one-time offline number.
    portfolio_fit as (
        select
            regr_slope(reserve_balance::float8, unit_count::float8) as slope,
            regr_intercept(reserve_balance::float8, unit_count::float8) as intercept
        from associations
        where unit_count is not null and reserve_balance is not null
    )
    select jsonb_build_object(
        'identity', (
            select jsonb_build_object(
                'hoa_code', a.hoa_code,
                'association_name', a.association_name,
                'city', a.city,
                'state', a.state
            ) from assoc a
        ),
        'financials', (
            select jsonb_build_object(
                'unit_count', a.unit_count,
                'monthly_dues', a.monthly_dues,
                'annual_dues_per_unit', case
                    when a.unit_count is null or a.monthly_dues is null then null
                    else round(a.monthly_dues * 12 / a.unit_count, 2)
                end,
                'reserve_balance', a.reserve_balance,
                -- "Years of dues banked" -- self-contained, unlike a raw
                -- per-unit dollar figure, which means nothing without
                -- seeing the rest of the portfolio alongside it.
                'reserve_coverage_years', case
                    when a.monthly_dues is null or a.monthly_dues = 0 or a.reserve_balance is null then null
                    else round(a.reserve_balance / (a.monthly_dues * 12), 1)
                end,
                'has_reserve_study', a.has_reserve_study,
                'last_reserve_study', a.last_reserve_study,
                'reserve_study_staleness_years', case
                    when a.last_reserve_study is null then null
                    else round(((current_date - a.last_reserve_study) / 365.25)::numeric, 1)
                end,
                'reserve_vs_peers', (
                    select case
                        when a.unit_count is null or a.reserve_balance is null or pf.slope is null then null
                        else jsonb_build_object(
                            'expected_reserve_balance',
                                round((pf.intercept + pf.slope * a.unit_count)::numeric, 0),
                            'pct_vs_expected',
                                round((
                                    (a.reserve_balance::float8 - (pf.intercept + pf.slope * a.unit_count))
                                    / (pf.intercept + pf.slope * a.unit_count) * 100
                                )::numeric, 1)
                        )
                    end
                    from portfolio_fit pf
                )
            ) from assoc a
        ),
        'current_board', (
            select coalesce(jsonb_agg(
                jsonb_build_object(
                    'full_name', cb.full_name,
                    'role', cb.role,
                    'email', cb.email,
                    'term_start', cb.term_start
                )
                order by sr.rank
            ), '[]'::jsonb)
            from current_board cb
            join standard_roles sr on sr.role = cb.role
        ),
        -- Former board members, most recently departed first -- kept
        -- visible rather than silently dropped once a term ends.
        'past_board', (
            select coalesce(jsonb_agg(
                jsonb_build_object(
                    'full_name', pb.full_name,
                    'role', pb.role,
                    'email', pb.email,
                    'term_start', pb.term_start,
                    'term_end', pb.term_end
                )
                order by pb.term_end desc, pb.role
            ), '[]'::jsonb)
            from past_board pb
        ),
        -- Operationalizes the §3 governance-gap finding (SR-01/09/10/12
        -- always missing the same two seats) as a queryable fact per
        -- association, instead of leaving it as a one-time observation.
        'board_completeness', (
            select jsonb_build_object(
                'filled', count(distinct cb.role),
                'total', (select count(*) from standard_roles),
                'missing_roles', (
                    select coalesce(jsonb_agg(sr.role order by sr.rank), '[]'::jsonb)
                    from standard_roles sr
                    where sr.role not in (select role from current_board)
                )
            )
            from current_board cb
        ),
        'vendors', (
            select coalesce(jsonb_agg(
                jsonb_build_object(
                    'vendor_name', vl.vendor_name,
                    'trade', vl.trade,
                    'phone', vl.phone,
                    'email', vl.email
                )
                order by vl.trade, vl.vendor_name
            ), '[]'::jsonb)
            from vendor_list vl
        ),
        'has_any_vendors', exists (select 1 from vendor_list)
    );
$$;
