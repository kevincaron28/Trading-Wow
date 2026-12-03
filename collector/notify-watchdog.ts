/**
 * Start the Collector watchdog on GitHub now (a repository_dispatch "collector-check"), at the end of every collector
 * run, a killed one included (collector/publish.sh). GitHub runs scheduled workflows only when it can: on 3 Dec 2026 the
 * watchdog's half-hourly schedule ran a few times a day, so a failure could go unseen for hours.
 *
 *   node collector/notify-watchdog.ts
 *
 * Token: RECAP_DISPATCH_TOKEN or else GITHUB_TOKEN (as collector/discord-recap.ts dispatch); repository:
 * RECAP_DISPATCH_REPO (default kevincaron28/Trading-Wow). Never a reason to fail the run.
 */
export {};
const token = process.env.RECAP_DISPATCH_TOKEN || process.env.GITHUB_TOKEN;
const repo = process.env.RECAP_DISPATCH_REPO || "kevincaron28/Trading-Wow";
if (!token || !/^[\w.-]+\/[\w.-]+$/.test(repo)) {
  console.log("watchdog not started (no dispatch token)");
} else {
  try {
    const res = await fetch(`https://api.github.com/repos/${repo}/dispatches`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "goblin-ledger-collector" },
      body: JSON.stringify({ event_type: "collector-check" }),
      signal: AbortSignal.timeout(15_000),
    });
    console.log(res.status === 204 ? "watchdog started" : `watchdog not started (GitHub answered HTTP ${res.status})`);
  } catch (error) {
    console.log(`watchdog not started (${error instanceof Error ? error.message : "error"})`);
  }
}
