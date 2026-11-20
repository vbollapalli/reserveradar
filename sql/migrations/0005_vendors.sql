-- Task 1: vendors + association_vendors
-- trade is deliberately free text, not a CHECK-bounded enum like role was --
-- unlike the 5 fixed board roles, the set of vendor trades is open-ended
-- and expected to grow as new vendors are onboarded.
-- service_area is a plain array on vendors (not a join table): the towns
-- it lists aren't modeled as their own entity anywhere in this schema, so
-- there's nothing for a join table to reference with real FK integrity.

create table vendors (
    id bigint generated always as identity primary key,
    vendor_name text not null,
    trade text not null,
    phone text,
    email text,
    coi_on_file boolean,
    service_area text[]
);

create table association_vendors (
    id bigint generated always as identity primary key,
    vendor_id bigint not null references vendors (id),
    hoa_code text not null references associations (hoa_code),
    unique (vendor_id, hoa_code)
);

create index on association_vendors (hoa_code);
create index on association_vendors (vendor_id);

-- Same RLS pattern as the Task 1 tables: public read, writes locked to
-- the service_role key used by the ETL pipeline.
alter table vendors enable row level security;
create policy "Public read access" on vendors for select using (true);

alter table association_vendors enable row level security;
create policy "Public read access" on association_vendors for select using (true);
