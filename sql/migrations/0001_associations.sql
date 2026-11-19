-- Task 1: associations table
-- Created first because board_memberships (next migration) has a foreign key to it.

create table associations (
    hoa_code text primary key,
    association_name text not null,
    city text not null,
    state char(2) not null check (state in (
        'AL','AK','AZ','AR','CA','CO','CT','DE','FL','GA','HI','ID','IL','IN','IA',
        'KS','KY','LA','ME','MD','MA','MI','MN','MS','MO','MT','NE','NV','NH','NJ',
        'NM','NY','NC','ND','OH','OK','OR','PA','RI','SC','SD','TN','TX','UT','VT',
        'VA','WA','WV','WI','WY'
    )),
    unit_count integer check (unit_count > 0),
    monthly_dues numeric(10,2) check (monthly_dues >= 0),
    fiscal_year_end smallint check (fiscal_year_end between 1 and 12),
    reserve_balance numeric(12,2) check (reserve_balance >= 0),
    last_reserve_study date,
    has_reserve_study boolean not null,
    board_email text
);
