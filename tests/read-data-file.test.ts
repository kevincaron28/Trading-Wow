import { execFile } from "node:child_process";
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterEach, describe, expect, it } from "vitest";

// collector/read-data-file.sh against a stand-in for GitHub: `raw` and `api` are the statuses each source answers, in order
// (the last one repeats).
let server: Server | undefined;
afterEach(() => server?.close());

async function read(raw: number[], api: number[]) {
  const seen = { raw: 0, api: 0 };
  server = createServer((req, res) => {
    const source = req.url!.startsWith("/raw/") ? "raw" : "api";
    const answers = source === "raw" ? raw : api;
    const code = answers[Math.min(seen[source]++, answers.length - 1)]!;
    res.writeHead(code).end(code === 200 ? `{"from":"${source}"}` : "an error page");
  });
  await new Promise<void>((done) => server!.listen(0, "127.0.0.1", done));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const env = { ...process.env, NO_PROXY: "127.0.0.1", no_proxy: "127.0.0.1", REPO: "o/r", GH_TOKEN: "t", RAW_BASE: `${base}/raw`, API_BASE: `${base}/api`, RETRY_DELAY: "1" };
  return new Promise<{ code: number; out: string; seen: typeof seen }>((done) =>
    execFile("bash", ["collector/read-data-file.sh", "status.json"], { env }, (error, out) => done({ code: error ? Number(error.code) : 0, out, seen })));
}

describe("the watchdog reads the data branch (false alert of 24 Dec 2026)", () => {
  it("reads the file, asking once", async () => {
    expect(await read([200], [200])).toEqual({ code: 0, out: '{"from":"raw"}', seen: { raw: 1, api: 0 } });
  });

  it("rides out one HTTP 503", async () => {
    expect(await read([503, 200], [200])).toEqual({ code: 0, out: '{"from":"raw"}', seen: { raw: 2, api: 0 } });
  });

  it("asks GitHub's API when the file server stays down", async () => {
    expect(await read([503], [200])).toMatchObject({ code: 0, out: '{"from":"api"}' });
  }, 20_000);

  it("says missing (44) only when the API says so", async () => {
    expect(await read([404], [404])).toMatchObject({ code: 44, out: "" });
    server?.close();
    expect(await read([404], [200])).toMatchObject({ code: 0, out: '{"from":"api"}' });
  });

  it("says unreadable (1), not missing, when GitHub is down", async () => {
    expect(await read([503], [503])).toMatchObject({ code: 1, out: "" });
  }, 20_000);
});
