// Signs a release's update.json with the owner's key, which lives outside this repository (docs/SIGNED_UPDATES.md).
//
//   node scripts/sign-update.mjs keygen --out <folder outside the repo>
//       makes a key pair once; prints the public key line for src/app/updateKeys.ts
//   node scripts/sign-update.mjs sign --manifest <update.json> --bundle <web-bundle.zip> --dist <dist folder>
//       checks the bundle against the manifest's SHA-256 and, file by file, against your own `npm run build:app`,
//       then writes the signature into update.json. The key: --key <private.pem> or GOBLIN_UPDATE_SIGNING_KEY.
//       --no-compare signs without --dist: only for a bundle you have checked another way.
import { createHash, createPrivateKey, createPublicKey, generateKeyPairSync, sign as cryptoSign, verify as cryptoVerify } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, isAbsolute, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { inflateRawSync } from "node:zlib";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const KEY_FILE = "goblin-ledger-update-p256.pem";

/** True when `path` is this repository or inside it. */
export function insideRepo(path, root = repo) {
  const rel = relative(root, resolve(path));
  return rel === "" || (!rel.startsWith("..") && !isAbsolute(rel));
}

/** The same text as src/app/updateSignature.ts. */
export function signedText(m) {
  return ["goblin-ledger-update-v1", m.version, String(m.versionCode), String(m.minNativeBuild), m.bundleUrl, m.bundleSha256, m.apkUrl, m.apkSha256 ?? ""].join("\n");
}

export const publicKeyOf = (privateKey) => createPublicKey(privateKey).export({ format: "der", type: "spki" }).toString("base64");

export function signManifest(manifest, privateKey) {
  const signature = cryptoSign("sha256", Buffer.from(signedText(manifest)), { key: privateKey, dsaEncoding: "ieee-p1363" });
  return { ...manifest, signature: signature.toString("base64") };
}

export function verifyManifest(manifest, publicKey) {
  const key = createPublicKey({ key: Buffer.from(publicKey, "base64"), format: "der", type: "spki" });
  return typeof manifest.signature === "string"
    && cryptoVerify("sha256", Buffer.from(signedText(manifest)), { key, dsaEncoding: "ieee-p1363" }, Buffer.from(manifest.signature, "base64"));
}

/** The files in a zip (name -> content), read from its central directory. Stored and deflated entries only. */
export function zipFiles(zip) {
  let end = zip.length - 22;
  while (end >= 0 && zip.readUInt32LE(end) !== 0x06054b50) end--;
  if (end < 0) throw new Error("Not a zip file.");
  const count = zip.readUInt16LE(end + 10);
  let at = zip.readUInt32LE(end + 16);
  const files = new Map();
  for (let i = 0; i < count; i++) {
    if (zip.readUInt32LE(at) !== 0x02014b50) throw new Error("Damaged zip directory.");
    const method = zip.readUInt16LE(at + 10);
    const size = zip.readUInt32LE(at + 20);
    const nameLength = zip.readUInt16LE(at + 28);
    const next = at + 46 + nameLength + zip.readUInt16LE(at + 30) + zip.readUInt16LE(at + 32);
    const local = zip.readUInt32LE(at + 42);
    const name = zip.toString("utf8", at + 46, at + 46 + nameLength);
    if (!name.endsWith("/")) {
      const start = local + 30 + zip.readUInt16LE(local + 26) + zip.readUInt16LE(local + 28);
      const data = zip.subarray(start, start + size);
      if (method !== 0 && method !== 8) throw new Error(`${name}: unsupported compression.`);
      if (files.has(name)) throw new Error(`${name}: listed twice.`);
      files.set(name, method === 8 ? inflateRawSync(data) : Buffer.from(data));
    }
    at = next;
  }
  return files;
}

function folderFiles(root, at = root, out = new Map()) {
  for (const entry of readdirSync(at, { withFileTypes: true })) {
    const path = join(at, entry.name);
    if (entry.isDirectory()) folderFiles(root, path, out);
    else out.set(relative(root, path).replaceAll("\\", "/"), readFileSync(path));
  }
  return out;
}

/** Names that differ between the release's bundle and your own build (empty: the same). */
export function differences(zip, dist) {
  const released = zipFiles(zip);
  const built = folderFiles(dist);
  const names = new Set([...released.keys(), ...built.keys()]);
  return [...names].filter((name) => !released.has(name) || !built.has(name) || !released.get(name).equals(built.get(name))).sort();
}

export function keygen(out) {
  if (!out) throw new Error("Give --out <folder>: a folder outside this repository (for example %USERPROFILE%\\.goblin-update-key).");
  if (insideRepo(out)) throw new Error("Refused: the private key must not be written inside the repository.");
  const file = join(resolve(out), KEY_FILE);
  if (existsSync(file)) throw new Error(`${file} already exists; it is never overwritten.`);
  mkdirSync(resolve(out), { recursive: true });
  const { privateKey } = generateKeyPairSync("ec", { namedCurve: "P-256" });
  writeFileSync(file, privateKey.export({ format: "pem", type: "pkcs8" }), { mode: 0o600, flag: "wx" });
  return { file, publicKey: publicKeyOf(privateKey) };
}

export function sign({ manifest, bundle, dist, key, compare = true }) {
  if (!manifest || !bundle) throw new Error("Give --manifest <update.json> and --bundle <web-bundle.zip>.");
  if (!key) throw new Error("Give --key <private.pem> or set GOBLIN_UPDATE_SIGNING_KEY.");
  if (insideRepo(key)) throw new Error("Refused: the private key must live outside the repository.");
  const data = JSON.parse(readFileSync(manifest, "utf8"));
  const zip = readFileSync(bundle);
  const sha = createHash("sha256").update(zip).digest("hex");
  if (sha !== data.bundleSha256) throw new Error("Refused: this bundle's SHA-256 is not the one in update.json.");
  if (compare) {
    if (!dist) throw new Error("Give --dist <folder of your own `npm run build:app`> (or --no-compare).");
    const changed = differences(zip, dist);
    if (changed.length) throw new Error(`Refused: the release's bundle differs from your build: ${changed.slice(0, 10).join(", ")}`);
  }
  delete data.signature;
  const signed = signManifest(data, createPrivateKey(readFileSync(key)));
  writeFileSync(manifest, JSON.stringify(signed, null, 2) + "\n");
  return signed;
}

function option(args, name) {
  const at = args.indexOf(name);
  return at >= 0 ? args[at + 1] : undefined;
}

async function main(args) {
  const [command] = args;
  if (command === "keygen") {
    const made = keygen(option(args, "--out"));
    console.log(`Private key written to ${made.file}. Keep it there and in your password manager; never commit or upload it.`);
    console.log("Add this public key to UPDATE_PUBLIC_KEYS in src/app/updateKeys.ts:");
    console.log(`  "${made.publicKey}",`);
    return 0;
  }
  if (command === "sign") {
    const key = option(args, "--key") ?? process.env.GOBLIN_UPDATE_SIGNING_KEY;
    const signed = sign({ manifest: option(args, "--manifest"), bundle: option(args, "--bundle"), dist: option(args, "--dist"), key, compare: !args.includes("--no-compare") });
    const publicKey = publicKeyOf(createPrivateKey(readFileSync(key)));
    const listed = readFileSync(join(repo, "src", "app", "updateKeys.ts"), "utf8").includes(`"${publicKey}"`);
    console.log(`Signed update.json for ${signed.version}. Upload it to the release in place of the unsigned one.`);
    if (!listed) {
      console.error("Warning: this key is not in src/app/updateKeys.ts here, so apps built from this checkout will not trust it.");
      return 1;
    }
    return 0;
  }
  console.error("Usage: node scripts/sign-update.mjs keygen --out <folder> | sign --manifest <json> --bundle <zip> --dist <folder> [--key <pem>]");
  return 2;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).then(
    (code) => (process.exitCode = code),
    (error) => {
      console.error(error instanceof Error ? error.message : String(error));
      process.exitCode = 1;
    },
  );
}
