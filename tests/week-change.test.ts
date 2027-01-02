import { describe, expect, it } from "vitest";
import { summarize } from "../src/ui/IndexesView";
import type { IndexSeries } from "../src/data/live";

const series = (hourly: [number, number][]): IndexSeries => ({ id: "gl100", periods: [], hourly });

describe("an index's change over 7 days", () => {
  it("compares with the value a week earlier, at most a day older", () => {
    expect(summarize(series([[0, 50], [1, 80], [100, 90], [169, 100]]))!.change7d).toBeCloseTo(25);
    expect(summarize(series([[0, 80], [100, 90], [192, 100]]))!.change7d).toBeCloseTo(25);
  });
  it("is unknown without one", () => {
    expect(summarize(series([[0, 80], [100, 90], [167, 100]]))!.change7d).toBeNull();
    expect(summarize(series([[0, 80], [100, 90], [193, 100]]))!.change7d).toBeNull();
  });
});
