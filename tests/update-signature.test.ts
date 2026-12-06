import { createHash, generateKeyPairSync } from "node:crypto";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { deflateRawSync } from "node:zlib";
import { describe, expect, it } from "vitest";
import { UPDATE_PUBLIC_KEYS } from "../src/app/updateKeys";
import { signedText, updateTrusted } from "../src/app/updateSignature";
import type { UpdateManifest } from "../src/app/updates";
// @ts-expect-error: a plain Node script without types.
import * as tool from "../scripts/sign-update.mjs";

const manifest: UpdateManifest = {
  version: "1.4.1", versionCode: 10401, minNativeBuild: 10400,
  bundleUrl: "https://example.test/web-bundle.zip", bundleSha256: "ab".repeat(32),
  apkUrl: "https://example.test/goldline.apk", apkSha256: "cd".repeat(32),
};
const pair = () => generateKeyPairSync("ec", { namedCurve: "P-256" });

/** A minimal zip, as `zip -r` writes it: local headers, then the central directory. */
function zipOf(files: Record<string, string>): Buffer {
  const parts: Buffer[] = [];
  const directory: Buffer[] = [];
  let offset = 0;
  for (const [name, content] of Object.entries(files)) {
    const data = deflateRawSync(Buffer.from(content));
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(8, 8);
    local.writeUInt32LE(data.length, 18);
    local.writeUInt16LE(name.length, 26);
    const central = Buffer.alloc(46);
    central.writeUInt32LE(0x02014b50, 0);
    central.writeUInt16LE(8, 10);
    central.writeUInt32LE(data.length, 20);
    central.writeUInt16LE(name.length, 28);
    central.writeUInt32LE(offset, 42);
    parts.push(local, Buffer.from(name), data);
    directory.push(central, Buffer.from(name));
    offset += 30 + name.length + data.length;
  }
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(Object.keys(files).length, 10);
  end.writeUInt32LE(offset, 16);
  return Buffer.concat([...parts, ...directory, end]);
}

describe("signed update.json", () => {
  it("is signed over the same text by the script and read by the app", () => {
    expect(tool.signedText(manifest)).toBe(signedText(manifest));
    expect(tool.signedText({ ...manifest, apkSha256: undefined })).toBe(signedText({ ...manifest, apkSha256: undefined }));
  });

  it("is trusted only with a listed key's signature over unchanged fields", async () => {
    const { privateKey } = pair();
    const publicKey = tool.publicKeyOf(privateKey) as string;
    const signed = tool.signManifest(manifest, privateKey) as UpdateManifest;
    expect(tool.verifyManifest(signed, publicKey)).toBe(true);
    expect(await updateTrusted(signed, [publicKey])).toBe(true);
    expect(await updateTrusted(signed, [tool.publicKeyOf(pair().privateKey), publicKey])).toBe(true);
    expect(await updateTrusted(signed, [tool.publicKeyOf(pair().privateKey)])).toBe(false);
    expect(await updateTrusted(manifest, [publicKey])).toBe(false);
    expect(await updateTrusted({ ...signed, signature: "not base64!" }, [publicKey])).toBe(false);
    for (const field of ["version", "bundleUrl", "bundleSha256", "apkUrl", "apkSha256"] as const) {
      expect(await updateTrusted({ ...signed, [field]: `${signed[field]}1` }, [publicKey]), field).toBe(false);
    }
    expect(await updateTrusted({ ...signed, minNativeBuild: 1 }, [publicKey])).toBe(false);
  });

  it("keeps today's behaviour until the owner lists a key", async () => {
    expect(await updateTrusted(manifest, [])).toBe(true);
    // A listed key must be usable: a P-256 public key in SPKI form.
    for (const key of UPDATE_PUBLIC_KEYS) expect(Buffer.from(key, "base64")).toHaveLength(91);
  });

  it("checks the signature before anything is downloaded", () => {
    const code = readFileSync(new URL("../src/app/updates.ts", import.meta.url), "utf8");
    const check = code.indexOf("updateTrusted(manifest, UPDATE_PUBLIC_KEYS)");
    expect(check).toBeGreaterThan(0);
    expect(check).toBeLessThan(code.indexOf("CapacitorUpdater.download("));
    expect(check).toBeLessThan(code.indexOf("downloadAndInstallApk(manifest)"));
  });
});

describe("scripts/sign-update.mjs", () => {
  it("signs only a bundle that matches update.json and the owner's own build, with a key outside the repo", () => {
    const dir = mkdtempSync(join(tmpdir(), "goblin-sign-"));
    try {
      const files = { "index.html": "<p>app</p>", "assets/main.js": "console.log(1)" };
      const zip = zipOf(files);
      mkdirSync(join(dir, "dist", "assets"), { recursive: true });
      for (const [name, content] of Object.entries(files)) writeFileSync(join(dir, "dist", name), content);
      writeFileSync(join(dir, "web-bundle.zip"), zip);
      const json = join(dir, "update.json");
      writeFileSync(json, JSON.stringify({ ...manifest, bundleSha256: createHash("sha256").update(zip).digest("hex") }));
      const made = tool.keygen(join(dir, "key"));
      const args = { manifest: json, bundle: join(dir, "web-bundle.zip"), dist: join(dir, "dist"), key: made.file };
      expect(() => tool.keygen(join(dir, "key"))).toThrow(/already exists/);
      expect(() => tool.keygen("scripts/key")).toThrow(/inside the repository/);
      expect(() => tool.sign({ ...args, key: "package.json" })).toThrow(/outside the repository/);
      expect(() => tool.sign({ ...args, dist: undefined })).toThrow(/--dist/);
      const signed = tool.sign(args);
      expect(tool.verifyManifest(signed, made.publicKey)).toBe(true);
      expect(JSON.parse(readFileSync(json, "utf8")).signature).toBe(signed.signature);

      writeFileSync(join(dir, "dist", "assets", "main.js"), "console.log(2)");
      expect(() => tool.sign(args)).toThrow(/differs from your build: assets\/main\.js/);
      writeFileSync(join(dir, "web-bundle.zip"), zipOf({ "index.html": "evil" }));
      expect(() => tool.sign(args)).toThrow(/SHA-256/);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});
