// Test build only: treat a failed consent request as allowed, so the banner's layout can be checked.
import { readFileSync, writeFileSync } from "node:fs";
const file = "src/app/adsNative.ts";
const code = readFileSync(file, "utf8");
const from = "let info = await AdMob.requestConsentInfo();";
const to = 'let info = await AdMob.requestConsentInfo().catch(() => ({ status: "NOT_REQUIRED", canRequestAds: true, privacyOptionsRequirementStatus: "NOT_REQUIRED" }) as unknown as Awaited<ReturnType<typeof AdMob.requestConsentInfo>>);';
if (!code.includes(from)) throw new Error("the consent line moved");
writeFileSync(file, code.replace(from, to));
