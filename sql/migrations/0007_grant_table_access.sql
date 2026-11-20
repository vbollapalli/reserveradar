-- RLS policies restrict *which rows* a role can see; they don't substitute
-- for the base GRANT SELECT a role needs just to query a table at all. Our
-- earlier migrations enabled RLS with public-read policies but never
-- granted the underlying privilege, so Supabase's `anon` role (what the
-- Next.js app authenticates as via the publishable key) was blocked before
-- RLS even ran.
grant select on associations, people, board_memberships, vendors, association_vendors
    to anon, authenticated;
