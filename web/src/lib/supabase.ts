import { createClient } from "@supabase/supabase-js";

// Server-side client (Server Components / API routes only). Uses the public
// anon key -- safe to expose, since every table it touches is public-read
// via RLS. No client-side Supabase usage in this app: the page is a Server
// Component, so this file never ships to the browser.
export const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
);
