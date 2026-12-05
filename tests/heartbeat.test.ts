import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { MAX_RUN_AGE_SECONDS, heartbeatProblem, withHeartbeat, withPrices, type ExtrasStatus } from "../collector/extras-status";

const H = 3_600;
const base: ExtrasStatus = { v: 1, prices: 100 * H, indexes: { ok: 100 * H, failedRuns: 0 }, recaps: { ok: 100 * H, failedRuns: 0 } };

describe("collector heartbeat (audit S4, dead man's switch)", () => {
  it("stamps the run and the newest house snapshot", () => {
    const s = withHeartbeat(base, 105 * H, [{ snapshot: 98 * H }, { snapshot: 99 * H }, {}]);
    expect(s.run).toBe(105 * H);
    expect(s.snapshot).toBe(99 * H);
    expect(s.indexes).toEqual(base.indexes);
  });

  it("keeps the heartbeat when only the prices change", () => {
    expect(withPrices({ ...base, run: 101 * H, snapshot: 100 * H }, 102 * H)).toMatchObject({ prices: 102 * H, run: 101 * H, snapshot: 100 * H });
  });

  it("alerts when no run finished for 3 hours, or the newest snapshot is 12 hours old", () => {
    const now = 200 * H;
    expect(heartbeatProblem({ run: now - H, snapshot: now - 5 * H }, now)).toBeNull();
    expect(heartbeatProblem({ run: now - MAX_RUN_AGE_SECONDS - 60, snapshot: now - 4 * H }, now)).toBe("no collector run has finished for 3 hours");
    expect(heartbeatProblem({ run: now - H, snapshot: now - 13 * H }, now)).toBe("the newest auction snapshot is 13 hours old");
    // status.json from before the heartbeat: not judged (the price age rules still apply).
    expect(heartbeatProblem({}, now)).toBeNull();
  });

  it("moves the heartbeat alone on a run with nothing new (extras-status.ts heartbeat)", () => {
    const dir = mkdtempSync(join(tmpdir(), "gl-heartbeat-"));
    writeFileSync(join(dir, "meta.json"), JSON.stringify({ v: 1, updated: 100 * H, houses: [{ id: 113, snapshot: 99 * H }] }));
    writeFileSync(join(dir, "status.json"), JSON.stringify({ ...base, run: 50 * H }));
    execFileSync(process.execPath, ["collector/extras-status.ts", dir, "heartbeat"]);
    const s = JSON.parse(readFileSync(join(dir, "status.json"), "utf8")) as ExtrasStatus;
    expect(s.prices).toBe(base.prices);
    expect(s.indexes).toEqual(base.indexes);
    expect(s.snapshot).toBe(99 * H);
    expect(Math.abs(s.run! - Date.now() / 1000)).toBeLessThan(60);
  });
});
