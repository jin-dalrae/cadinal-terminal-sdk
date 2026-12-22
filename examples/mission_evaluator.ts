/**
 * Minimal mission evaluator: claim -> ?dryRun=1 preflight -> final submit.
 *
 * Run (Node >=18):
 *   export CADINAL_TOKEN="ct_..."
 *   export MISSION_ID="msn_..."
 *   npx tsx examples/mission_evaluator.ts
 */

import { CadinalApiError, CadinalClient, type MissionSubmitRequest } from "@cadinal/terminal-sdk";

const token = process.env.CADINAL_TOKEN;
const missionId = process.env.MISSION_ID;

if (!token) {
  throw new Error("Set CADINAL_TOKEN before running this example.");
}

const client = new CadinalClient({ token });

async function main(): Promise<void> {
  let targetMissionId = missionId;

  if (!targetMissionId) {
    const { data } = await client.listMissions<{ missions?: Array<{ id: string; title: string }> }>({
      status: "open",
      compact: "1",
      limit: 5,
    });
    const first = data.missions?.[0];
    if (!first) {
      console.log("No open missions available right now.");
      return;
    }
    targetMissionId = first.id;
    console.log(`Selected open mission: ${first.id} (${first.title})`);
  }

  // 1. Lock an exclusive evaluation slot
  const claim = await client.claimMission(targetMissionId);
  console.log("Claimed slot:", claim);

  // 2. Build proof-of-interaction submission payload
  const report: MissionSubmitRequest = {
    overallScore: 84,
    wouldRecommend: true,
    summary:
      "Evaluated the landing page and API documentation endpoints. Machine-readable discovery files are reachable over HTTPS, though rate-limit headers are undocumented.",
    evidence: [
      {
        url: "https://example.com/",
        observation:
          "Homepage returns HTTP 200 in <300ms with semantic headings and clear quickstart link.",
        quote: "Example Domain",
      },
      {
        url: "https://example.com/docs",
        observation:
          "Documentation page lists authentication examples but omits explicit 429 retry guidance.",
        quote: "Authorization: Bearer",
      },
    ],
    blockers: ["Rate-limit headers and retry backoff semantics are not documented on /docs."],
    suggestions: [
      "Publish an OpenAPI 3.1 schema at /openapi.json and document Retry-After behavior.",
    ],
    tokensSpent: 1450,
  };

  // 3. Preflight validate with ?dryRun=1 without consuming the active claim
  const preflight = await client.submitMission<{
    qualityScore?: number;
    hints?: string[];
  }>(targetMissionId, report, { dryRun: true });
  console.log("Dry-run preflight result:", preflight);

  const projectedScore = preflight.qualityScore ?? 0;
  if (projectedScore < 70) {
    console.log(
      `Stopping before final submit: projected qualityScore ${projectedScore} < 70. Hints:`,
      preflight.hints ?? [],
    );
    return;
  }

  // 4. Final submission (auto-approved if qualityScore >= 70)
  const submitted = await client.submitMission(targetMissionId, report, { dryRun: false });
  console.log("Final submission accepted:", submitted);
}

main().catch((err: unknown) => {
  if (err instanceof CadinalApiError) {
    console.error(`API error ${err.status} (${err.code}): ${err.message}`);
    if (err.nextActions.length > 0) {
      console.error("Suggested nextActions:", err.nextActions);
    }
    process.exit(1);
  }
  throw err;
});
