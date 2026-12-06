# Signed app updates

Installed apps take new web code from the latest GitHub release (`update.json`, `web-bundle.zip`), without a Play review.
Since audit item Q1 (2 December 2026, finding 6) `update.json` can carry a signature made with a key that is **not on
GitHub**, so that someone who can edit releases (a leaked token, a stolen account) cannot make phones run their code.

**State today: off.** `src/app/updateKeys.ts` lists no key, so apps accept updates as before (SHA-256 only). Listing a
key turns it on for the apps built from then on. Older installs keep accepting unsigned updates until they update.

## Turn it on (once)

1. Make the key on your PC, outside the repository:

```powershell
node scripts/sign-update.mjs keygen --out "$env:USERPROFILE\.goblin-update-key"
```

2. Copy the printed public key into `UPDATE_PUBLIC_KEYS` in `src/app/updateKeys.ts`, commit and merge it.
3. Back up the private key like the upload key (docs/KEY_BACKUP.md): password manager and offline copy.
4. Set the path once for your shell (not a secret, but never put the file in a repository):

```powershell
$env:GOBLIN_UPDATE_SIGNING_KEY = "$env:USERPROFILE\.goblin-update-key\goblin-ledger-update-p256.pem"
```

## Every release, after the tag has built

Until you sign, apps with a listed key ignore the new release (Settings shows "could not check for updates"); nothing
breaks.

1. Check out the tag you pushed and build the bundle yourself:

```powershell
npm ci
```

```powershell
npm run build:app
```

2. Download `update.json` and `web-bundle.zip` from the release page into a folder **outside** `dist`, for example
   `..\goblin-release`.
3. Sign. The script refuses a bundle whose SHA-256 is not the one in `update.json`, or whose files differ from your build:

```powershell
node scripts/sign-update.mjs sign --manifest ..\goblin-release\update.json --bundle ..\goblin-release\web-bundle.zip --dist dist
```

4. On the release page, edit the release: delete `update.json` and attach the signed one.

If the script says the bundle differs from your build, **do not sign** until you know why. Check that you are on the
released tag with a clean tree and ran `npm ci`. `--no-compare` skips the check and should stay unused.

## What it does and does not cover

- Covered: the version, version codes, both download addresses and both SHA-256 values. The updater checks the downloaded
  web bundle against the signed SHA-256.
- The APK (GitHub and kcaron.top builds) is also protected by Android itself: an update must carry the same app signing
  key. The CI release still holds that key as a repository secret (audit finding 6: move it to a protected environment).
- Google Play builds get native updates from Play; their web-bundle updates need the signature like the others.
- Still open from finding 6: rulesets protecting `main` and `v*` tags, and a collector token without code write access.

## Changing the key

Add the new public key beside the old one, release (signed with the old key), then sign with the new key and drop the old
one a few releases later. If the key is lost, apps with only that key stop taking web updates: ship a new app through
Play or a new APK with a new key.
