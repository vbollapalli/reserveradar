-- Task 1: people + board_memberships
-- See docs/schema_rationale.md for the identity-matching rationale (tiered
-- email/name evidence) and the current-membership derivation rule.

create table people (
    id bigint generated always as identity primary key,
    full_name text not null,
    email text
);

create table board_memberships (
    id bigint generated always as identity primary key,
    person_id bigint not null references people (id),
    hoa_code text not null references associations (hoa_code),
    role text not null check (role in (
        'President', 'Vice President', 'Treasurer', 'Secretary', 'Member at Large'
    )),
    term_start date not null,
    term_end date,
    unique (person_id, hoa_code, role, term_start)
);

create index on board_memberships (hoa_code);
create index on board_memberships (person_id);
