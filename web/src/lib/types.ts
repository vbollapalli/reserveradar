// Mirrors the jsonb shape returned by get_association_profile() (see
// sql/migrations/0006_get_association_profile.sql). identity and financials
// are null together (both come from the same `assoc` CTE, which is empty
// when hoa_code doesn't exist) -- everything else defaults to [] / false.
export type AssociationProfile = {
  identity: {
    hoa_code: string;
    association_name: string;
    city: string;
    state: string;
  } | null;
  financials: {
    unit_count: number | null;
    monthly_dues: number | null;
    annual_dues_per_unit: number | null;
    reserve_balance: number | null;
    reserve_coverage_years: number | null;
    has_reserve_study: boolean;
    last_reserve_study: string | null;
    reserve_study_staleness_years: number | null;
    reserve_vs_peers: {
      expected_reserve_balance: number;
      pct_vs_expected: number;
    } | null;
  } | null;
  current_board: BoardMember[];
  past_board: (BoardMember & { term_end: string })[];
  board_completeness: {
    filled: number;
    total: number;
    missing_roles: string[];
  };
  vendors: {
    vendor_name: string;
    trade: string;
    phone: string | null;
    email: string | null;
  }[];
  has_any_vendors: boolean;
};

type BoardMember = {
  full_name: string;
  role: string;
  email: string | null;
  term_start: string;
};
