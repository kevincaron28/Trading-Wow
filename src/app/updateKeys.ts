/**
 * Public keys the app accepts for update.json (docs/SIGNED_UPDATES.md): ECDSA P-256, base64 of the SPKI form, as printed
 * by `node scripts/sign-update.mjs keygen`. The private keys never come near this repository or GitHub.
 *
 * Empty: updates are accepted as before (SHA-256 only). With one key or more: a web bundle or APK is downloaded only when
 * update.json carries a signature made with one of them. Several keys may be listed while changing keys.
 */
export const UPDATE_PUBLIC_KEYS: readonly string[] = [];
