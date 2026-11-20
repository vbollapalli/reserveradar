"use client";

// Client Component: a Server Component page can't attach an onClick, so
// this tiny island is the only client-side code in an otherwise fully
// server-rendered app.
export function PrintButton() {
  return (
    <button
      onClick={() => window.print()}
      className="no-print rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
    >
      Print / Save as PDF
    </button>
  );
}
