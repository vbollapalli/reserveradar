-- A reserve study date can't exist if no reserve study has been performed.
-- See docs/schema_rationale.md: reserve_balance is deliberately NOT included
-- here, since "has a study" and "has a balance" are independent facts.

alter table associations
    add constraint reserve_study_consistency
    check (has_reserve_study or last_reserve_study is null);
