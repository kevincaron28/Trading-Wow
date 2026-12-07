import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { isIosBrowser } from "../src/app/webApp";

describe("iPhone web app", () => {
  it("shows the home screen tip in an iPhone or iPad browser tab only", () => {
    const iphone = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1";
    expect(isIosBrowser(iphone, false)).toBe(true);
    expect(isIosBrowser(iphone, true)).toBe(false);
    // iPadOS reports a Mac with touch points.
    expect(isIosBrowser("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", false, 5, "MacIntel")).toBe(true);
    expect(isIosBrowser("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", false, 0, "MacIntel")).toBe(false);
    expect(isIosBrowser("Mozilla/5.0 (Linux; Android 15; Pixel 9)", false, 5, "Linux armv8l")).toBe(false);
  });

  it("is installable: manifest, Apple tags and a service worker that never caches price files", () => {
    const manifest = JSON.parse(readFileSync("public/manifest.webmanifest", "utf8"));
    expect(manifest.display).toBe("standalone");
    expect(manifest.icons.some((i: { sizes: string }) => i.sizes === "512x512")).toBe(true);
    const html = readFileSync("index.html", "utf8");
    expect(html).toContain('name="apple-mobile-web-app-capable" content="yes"');
    expect(html).toContain('href="./apple-touch-icon.png"');
    const sw = readFileSync("public/sw.js", "utf8");
    expect(sw).toContain("url.origin !== self.location.origin");
  });
});
