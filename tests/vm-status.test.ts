import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { measureVm, vmProblem } from "../collector/extras-status.ts";

describe("collector VM health (status.json vm)", () => {
  it("is quiet without measures or when healthy", () => {
    expect(vmProblem({})).toBeNull();
    expect(vmProblem({ vm: { diskUsedPct: 60, diskFreeMb: 18000, gitMb: 260, pricesS: 700 } })).toBeNull();
  });

  it("warns on the 8 Dec 2026 state: full disk, huge .git, slow prices", () => {
    const p = vmProblem({ vm: { diskUsedPct: 95, diskFreeMb: 2355, gitMb: 34479, pricesS: 1560 } });
    expect(p).toContain("collector disk 95% full (2.3 GB free)");
    expect(p).toContain("the data .git is 33.7 GB");
    expect(p).toContain("the prices took 26 minutes");
  });

  it("warns on low free space alone", () => {
    expect(vmProblem({ vm: { diskUsedPct: 70, diskFreeMb: 3000 } })).toContain("disk 70% full");
  });

  it("measures the disk and keeps earlier values the run did not give", () => {
    const vm = measureVm(mkdtempSync(join(tmpdir(), "vm-")), { gitMb: 300, pricesS: 900 }, { GOBLIN_PRICES_S: "1200", GOBLIN_GIT_MB: "x" });
    expect(vm.pricesS).toBe(1200);
    expect(vm.gitMb).toBe(300);
    expect(vm.diskUsedPct).toBeGreaterThanOrEqual(0);
    expect(vm.diskFreeMb).toBeGreaterThan(0);
  });
});
