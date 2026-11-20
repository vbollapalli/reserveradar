import Link from "next/link";
import { supabase } from "@/lib/supabase";
import { StatusBadge } from "@/components/StatusBadge";
import { riskLevel } from "@/lib/status";

export const instant = false;

type Summary = {
  hoa_code: string;
  association_name: string;
  city: string;
  state: string;
  board_filled: number;
  has_reserve_study: boolean;
  has_any_vendors: boolean;
};

export default async function Home() {
  const { data, error } = await supabase.rpc("list_association_summaries");

  if (error) {
    throw new Error(`Failed to load associations: ${error.message}`);
  }

  const associations = (data ?? []) as Summary[];

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <header className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">Summit Ridge DataHub</h1>
        <p className="mt-1 text-gray-500">Select an association to view its live one-pager.</p>
      </header>

      <div className="divide-y divide-gray-100 rounded-lg border border-gray-200">
        {associations.map((a) => (
          <Link
            key={a.hoa_code}
            href={`/hoa/${a.hoa_code}`}
            className="flex items-center justify-between gap-4 px-5 py-4 hover:bg-gray-50"
          >
            <div>
              <div className="font-semibold text-gray-900">{a.association_name}</div>
              <div className="text-sm text-gray-500">
                {a.city}, {a.state} &middot; {a.hoa_code}
              </div>
            </div>
            <StatusBadge
              level={riskLevel([a.board_filled < 5, !a.has_reserve_study, !a.has_any_vendors])}
            />
          </Link>
        ))}
      </div>
    </main>
  );
}
