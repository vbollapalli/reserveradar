import Anthropic from "@anthropic-ai/sdk";
import type { AssociationProfile } from "./types";

// Server-only: reads ANTHROPIC_API_KEY, which is never NEXT_PUBLIC_-prefixed,
// so this file (and the key) never reaches the browser bundle.
const anthropic = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY });

const SYSTEM_PROMPT = `
You write a short "areas to watch" summary for an HOA association's internal
one-pager report, based strictly on the structured facts you're given --
never invent or assume anything beyond them.

Only raise something as a concern if the facts actually show a gap or risk:
missing board seats, no reserve study on file, low reserve coverage, a
reserve balance meaningfully below what's typical for similarly-sized
associations, or no vendors on file. If the facts don't show any of that,
say plainly that the association looks to be in good standing -- do not
manufacture a concern just to have something to say.

Write 2-4 plain sentences. No headers, no bullet points, no preamble like
"Based on the data provided".
`.trim();

// Returns null on any failure (bad key, rate limit, network) rather than
// throwing -- the structured data above this is the core deliverable; the
// AI narrative is a layer on top of it, and the page should still render
// fully (with a fallback message) if this call fails.
export async function generateAreasToWatch(profile: AssociationProfile): Promise<string | null> {
  if (!profile.financials) return null;

  const facts = {
    board: {
      seats_filled: `${profile.board_completeness.filled} of ${profile.board_completeness.total}`,
      missing_roles: profile.board_completeness.missing_roles,
    },
    reserve_study: profile.financials.has_reserve_study
      ? { on_file: true, years_since_last_study: profile.financials.reserve_study_staleness_years }
      : { on_file: false },
    reserve_coverage_years: profile.financials.reserve_coverage_years,
    reserve_vs_similarly_sized_peers_pct: profile.financials.reserve_vs_peers?.pct_vs_expected ?? null,
    has_any_vendors_on_file: profile.has_any_vendors,
  };

  try {
    const message = await anthropic.messages.create({
      // This endpoint/key appears to run extended thinking by default (not
      // something we requested), and thinking tokens count against
      // max_tokens -- a 200-token budget got entirely consumed by an empty
      // thinking block before any summary text was generated. Budgeting
      // generously for both.
      model: "claude-haiku-5-5",
      max_tokens: 1024,
      system: SYSTEM_PROMPT,
      messages: [
        {
          role: "user",
          content: `Association facts:\n${JSON.stringify(facts, null, 2)}`,
        },
      ],
    });

    // Don't assume content[0] is the text block -- a thinking block (or
    // other content type) can precede it depending on the endpoint/model.
    const textBlock = message.content.find((block) => block.type === "text");
    return textBlock ? textBlock.text.trim() : null;
  } catch (err) {
    console.error("areas-to-watch generation failed:", err);
    return null;
  }
}
