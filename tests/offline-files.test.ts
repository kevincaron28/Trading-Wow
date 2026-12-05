import { describe, expect, it } from "vitest";
import { LEGACY_PREFIX, OfflineFiles, memoryBackend, migrateLegacy } from "../src/lib/offlineFiles";
import { offlineKey } from "../src/data/live";

describe("offline price files (audit M3: out of localStorage)", () => {
  it("keeps files under a size cap, dropping the least recently saved first", async () => {
    const db = memoryBackend();
    const files = new OfflineFiles(Promise.resolve(db), 10, 6);
    await files.save("meta.json", "aaaa", 1);
    await files.save("h64/113/1.json", "bbbb", 2);
    await files.save("h64/113/2.json", "cccc", 3);
    expect([...db.files.keys()].sort()).toEqual(["h64/113/1.json", "h64/113/2.json"]);
    // Saved again: it becomes the newest.
    await files.save("h64/113/1.json", "bbbbb", 4);
    await files.save("latest/113.json", "dd", 5);
    expect([...db.files.keys()].sort()).toEqual(["h64/113/1.json", "latest/113.json"]);
    expect(await files.read("h64/113/1.json")).toBe("bbbbb");
    expect(await files.read("h64/113/2.json")).toBeNull();
  });

  it("does not keep a file over the per-file limit", async () => {
    const db = memoryBackend();
    const files = new OfflineFiles(Promise.resolve(db), 100, 6);
    await files.save("h64/113/1.json", "x".repeat(7), 1);
    expect(db.files.size).toBe(0);
  });

  it("reads the newest copy among the keys", async () => {
    const files = new OfflineFiles(Promise.resolve(memoryBackend()));
    await files.save("h2/113/5.json", "github", 10);
    await files.save("h64/113/5.json", "r2", 20);
    expect(await files.read("h64/113/5.json", "h2/113/5.json")).toBe("r2");
    await files.save("h2/113/5.json", "github, newer", 30);
    expect(await files.read("h64/113/5.json", "h2/113/5.json")).toBe("github, newer");
  });

  it("works without IndexedDB: nothing kept, nothing thrown", async () => {
    const files = new OfflineFiles(Promise.resolve(null));
    await files.save("meta.json", "{}");
    expect(await files.read("meta.json")).toBeNull();
  });

  it("keeps one copy of an R2 file for its four h2/ shards", () => {
    expect(offlineKey("h2/113/5.json", true)).toBe("h64/113/5.json");
    expect(offlineKey("h2/113/69.json", true)).toBe("h64/113/5.json");
    expect(offlineKey("h2/113/69.json", false)).toBe("h2/113/69.json");
    expect(offlineKey("meta.json", true)).toBe("meta.json");
  });

  it("moves the copies older versions kept in localStorage, and removes them there", async () => {
    const data = new Map<string, string>([[`${LEGACY_PREFIX}h2/113/5.json`, "old"], ["goldline:settings", '{"lang":"fr"}']]);
    const store = {
      get length() { return data.size; },
      key: (i: number) => [...data.keys()][i] ?? null,
      getItem: (k: string) => data.get(k) ?? null,
      removeItem: (k: string) => void data.delete(k),
    };
    const files = new OfflineFiles(Promise.resolve(memoryBackend()));
    expect(await migrateLegacy(store, files)).toBe(1);
    expect([...data.keys()]).toEqual(["goldline:settings"]);
    expect(await files.read("h2/113/5.json")).toBe("old");
  });
});
