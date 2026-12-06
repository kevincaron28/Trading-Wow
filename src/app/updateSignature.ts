/**
 * Publisher signature on update.json (audit 2 Dec 2026, finding 6): whoever can edit a GitHub release cannot make an
 * installed app run their code, because the signing key is kept off GitHub.
 *
 * The signature covers every field the app acts on, including the bundle's SHA-256, which the updater then checks against
 * the downloaded file. scripts/sign-update.mjs builds the same text (tests/update-signature.test.ts holds them together).
 */
import type { UpdateManifest } from "./updates";

export function signedText(m: UpdateManifest): string {
  return [
    "goblin-ledger-update-v1",
    m.version,
    String(m.versionCode),
    String(m.minNativeBuild),
    m.bundleUrl,
    m.bundleSha256,
    m.apkUrl,
    m.apkSha256 ?? "",
  ].join("\n");
}

function bytes(base64: string): Uint8Array<ArrayBuffer> {
  const raw = atob(base64);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

/** True when no key is listed yet, or the manifest is signed by one of the listed keys. */
export async function updateTrusted(m: UpdateManifest, publicKeys: readonly string[]): Promise<boolean> {
  if (publicKeys.length === 0) return true;
  if (typeof m.signature !== "string") return false;
  const text = new TextEncoder().encode(signedText(m));
  const algorithm = { name: "ECDSA", namedCurve: "P-256" };
  for (const publicKey of publicKeys) {
    try {
      const key = await crypto.subtle.importKey("spki", bytes(publicKey), algorithm, false, ["verify"]);
      if (await crypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, key, bytes(m.signature), text)) return true;
    } catch {
      // A damaged key or signature is not trusted.
    }
  }
  return false;
}
