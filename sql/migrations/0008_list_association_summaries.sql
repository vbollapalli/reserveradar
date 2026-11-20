-- Powers the new landing page: one cheap query listing every association
-- with just enough signal for a status badge (board fill count, reserve
-- study on file, any vendors on file) -- deliberately NOT the full
-- get_association_profile() per row (would mean 12 live regressions, and
-- the LLM summary never belongs here at all -- 12 LLM calls on one list
-- page would be slow and wasteful; the "areas to watch" narrative stays
-- scoped to the single-association detail page where it's actually read).
create or replace function list_association_summaries()
returns table (
    hoa_code text,
    association_name text,
    city text,
    state text,
    board_filled bigint,
    has_reserve_study boolean,
    has_any_vendors boolean
)
language sql
stable
as $$
    select
        a.hoa_code,
        a.association_name,
        a.city,
        a.state,
        (
            select count(distinct bm.role)
            from board_memberships bm
            where bm.hoa_code = a.hoa_code
              and (bm.term_end is null or bm.term_end >= current_date)
        ) as board_filled,
        a.has_reserve_study,
        exists (select 1 from association_vendors av where av.hoa_code = a.hoa_code) as has_any_vendors
    from associations a
    order by a.hoa_code;
$$;
