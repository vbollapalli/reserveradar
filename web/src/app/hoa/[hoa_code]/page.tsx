import Link from "next/link";
import { notFound } from "next/navigation";
import { supabase } from "@/lib/supabase";
import { generateAreasToWatch } from "@/lib/areas-to-watch";
import { StatusBadge } from "@/components/StatusBadge";
import { PrintButton } from "@/components/PrintButton";
import { riskLevel } from "@/lib/status";
import type { AssociationProfile } from "@/lib/types";

// Opts this route out of prerendering under Next.js 16's cacheComponents
// model -- the whole page depends on a per-request param (hoa_code) and a
// live Supabase read, so there's nothing here to prerender ahead of time.
export const instant = false;

function formatCurrency(value: number | null) {
  if (value === null) return "Not on file";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);
}

function formatDate(value: string | null) {
  if (!value) return "Not on file";
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function dash(value: string | null) {
  return value ?? "—";
}

export default async function AssociationPage({
  params,
}: {
  params: Promise<{ hoa_code: string }>;
}) {
  const { hoa_code } = await params;

  const { data, error } = await supabase.rpc("get_association_profile", {
    p_hoa_code: hoa_code,
  });

  if (error) {
    throw new Error(`Failed to load association profile: ${error.message}`);
  }

  const profile = data as AssociationProfile;

  // identity and financials are null together -- see lib/types.ts comment.
  if (!profile.identity || !profile.financials) {
    notFound();
  }

  const { identity, financials, current_board, past_board, board_completeness, vendors, has_any_vendors } = profile;

  // Fetched after the notFound() check above, so profile.financials is
  // guaranteed non-null here -- no point calling the LLM for a page that's
  // about to 404.
  const areasToWatch = await generateAreasToWatch(profile);

  // Same banding as the landing page, but with the richer flags this page
  // already has on hand (reserve coverage, not just presence of a study).
  const status = riskLevel([
    board_completeness.filled < board_completeness.total,
    !financials.has_reserve_study,
    !has_any_vendors,
    financials.reserve_coverage_years !== null && financials.reserve_coverage_years < 1,
  ]);

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <div className="no-print mb-4 flex items-center justify-between">
        <Link href="/" className="text-sm text-gray-500 hover:text-gray-700">
          &larr; All associations
        </Link>
        <PrintButton />
      </div>

      <header className="mb-10 border-b border-gray-200 pb-6">
        <div className="flex items-center justify-between gap-4">
          <h1 className="text-3xl font-bold text-gray-900">{identity.association_name}</h1>
          <StatusBadge level={status} />
        </div>
        <p className="mt-1 text-gray-500">
          {identity.city}, {identity.state} &middot; {identity.hoa_code}
        </p>
        <p className="mt-2 text-xs text-gray-400">
          Generated {new Date().toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })}
        </p>
      </header>

      {/* At-a-glance stats */}
      <section className="mb-10 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Stat label="Units" value={financials.unit_count ?? "Not on file"} />
        <Stat
          label="Annual dues / unit"
          value={financials.annual_dues_per_unit !== null ? formatCurrency(financials.annual_dues_per_unit) : "Not on file"}
        />
        <Stat
          label="Reserve coverage"
          value={financials.reserve_coverage_years !== null ? `${financials.reserve_coverage_years} yrs of dues` : "Not on file"}
        />
        <Stat label="Board seats filled" value={`${board_completeness.filled} / ${board_completeness.total}`} />
      </section>

      {/* AI-generated narrative, grounded in the structured facts above --
          never the source of truth itself, just a summary of it. */}
      <Section title="Areas to watch">
        <p className="rounded-lg bg-amber-50 p-4 text-sm leading-relaxed text-gray-800">
          {areasToWatch ?? "Summary unavailable right now. See the financial snapshot and governance sections below for the underlying details."}
        </p>
      </Section>

      {/* Financial detail */}
      <Section title="Financial snapshot">
        <dl className="grid grid-cols-1 gap-x-8 gap-y-3 sm:grid-cols-2">
          <Field label="Monthly dues (association total)" value={formatCurrency(financials.monthly_dues)} />
          <Field label="Reserve balance" value={formatCurrency(financials.reserve_balance)} />
          <Field
            label="Reserve vs. similarly-sized peers"
            value={
              financials.reserve_vs_peers
                ? `${financials.reserve_vs_peers.pct_vs_expected > 0 ? "+" : ""}${financials.reserve_vs_peers.pct_vs_expected}% vs. expected ${formatCurrency(financials.reserve_vs_peers.expected_reserve_balance)}`
                : "Not enough data to compare"
            }
          />
          <Field
            label="Reserve study"
            value={
              !financials.has_reserve_study
                ? "Not on file"
                : `${formatDate(financials.last_reserve_study)} (${financials.reserve_study_staleness_years} yrs ago)`
            }
          />
        </dl>
      </Section>

      {/* Governance */}
      <Section title="Current board">
        {board_completeness.missing_roles.length > 0 && (
          <p className="mb-3 text-sm text-amber-700">
            Missing: {board_completeness.missing_roles.join(", ")}
          </p>
        )}
        {current_board.length > 0 ? (
          <Table
            columns={["Role", "Name", "Email", "Term start"]}
            rows={current_board.map((m) => [m.role, m.full_name, dash(m.email), formatDate(m.term_start)])}
          />
        ) : (
          <p className="text-sm text-gray-500">No current board members on file.</p>
        )}
      </Section>

      {past_board.length > 0 && (
        <Section title="Past board members">
          <Table
            columns={["Role", "Name", "Email", "Term start", "Term end"]}
            rows={past_board.map((m) => [m.role, m.full_name, dash(m.email), formatDate(m.term_start), formatDate(m.term_end)])}
            muted
          />
        </Section>
      )}

      {/* Vendors */}
      <Section title="Vendors">
        {has_any_vendors ? (
          <Table
            columns={["Vendor", "Trade", "Phone", "Email"]}
            rows={vendors.map((v) => [v.vendor_name, v.trade, dash(v.phone), dash(v.email)])}
          />
        ) : (
          <p className="text-sm text-gray-500">No vendors on file for this association.</p>
        )}
      </Section>
    </main>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg border border-gray-200 p-4">
      <dt className="text-xs font-medium uppercase tracking-wide text-gray-500">{label}</dt>
      <dd className="mt-1 text-xl font-semibold text-gray-900">{value}</dd>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mb-10">
      <h2 className="mb-3 text-lg font-semibold text-gray-900">{title}</h2>
      {children}
    </section>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-gray-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-gray-900">{value}</dd>
    </div>
  );
}

function Table({ columns, rows, muted = false }: { columns: string[]; rows: (string | number)[][]; muted?: boolean }) {
  return (
    <table className="w-full border-collapse text-sm">
      <thead>
        <tr className="border-b border-gray-200 text-left text-xs uppercase tracking-wide text-gray-500">
          {columns.map((c) => (
            <th key={c} className="py-2 pr-4 font-medium">
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className={muted ? "text-gray-500" : "text-gray-900"}>
        {rows.map((row, i) => (
          <tr key={i} className="border-b border-gray-100">
            {row.map((cell, j) => (
              <td key={j} className="py-2 pr-4">
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
