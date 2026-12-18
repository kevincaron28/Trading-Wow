"""Download the free, official tools the 3D studio needs on a GitHub runner (or any Linux box).

Same tools ChatGPT verified on Kevin's PC: Blender 4.5 LTS (official release, sha256 checked),
MPFB from the official Blender extensions site, the official MakeHuman CC0 asset packs, and
Rhubarb Lip Sync from its official GitHub release. Nothing paid, no accounts, no keys.
Usage: python studio3d/ci/fetch_tools.py --dest ~/studio-tools
"""
import argparse, hashlib, html.parser, json, pathlib, re, shutil, subprocess, sys, tarfile, time, urllib.error, urllib.request, zipfile

BLENDER_DIR = "https://download.blender.org/release/Blender4.5/"
EXT_API = "https://extensions.blender.org/api/v1/extensions/"
PACKS_PAGE = "https://static.makehumancommunity.org/assets/assetpacks.html"
# The packs ChatGPT installed on the PC (studio3d/README.md): system assets, visemes, face units, suits.
PACKS = ("makehuman_system_assets", "visemes02", "faceunits01", "suits01",
         # v11 (Dec 18): CC0 premade parts to match ChatGPT's Grix sheet faster: round glasses, bushy brows, male shoes.
         "glasses01", "eyebrows01", "shoes01")
RHUBARB = "https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.13.0/Rhubarb-Lip-Sync-1.13.0-Linux.zip"

def get(url, tries=6):
    # Parallel render shards can hit a mirror's rate limit (403/429/5xx): back off and retry.
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "goldcandle-studio-ci"})
            with urllib.request.urlopen(req, timeout=600) as r: return r.read()
        except (urllib.error.URLError, TimeoutError) as e:
            if n == tries - 1: raise
            wait = 20 * (n + 1)
            print(f"retry {url} in {wait}s ({e})", flush=True); time.sleep(wait)

def save(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists(): path.write_bytes(get(url))
    print("fetched", url, path.stat().st_size, "bytes", hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
    return path

class Links(html.parser.HTMLParser):
    def __init__(self): super().__init__(); self.hrefs = []
    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k == "href" and v: self.hrefs.append(v)

def links(url):
    p = Links(); p.feed(get(url).decode("utf-8", "replace")); return [urllib.request.urljoin(url, h) for h in p.hrefs]

# Pinned build, checked against the official blender-4.5.18.sha256 on Dec 17. download.blender.org sometimes
# answers 403 to a GitHub runner, so the same file is also tried on Blender's official release mirrors;
# the pinned sha256 makes every copy verifiable, whichever server it came from.
BLENDER_VER = "4.5.18"
BLENDER_SHA = "1109ac2261edee8d1074283ddefc6f150a7590e1d6c73ac00144ce64cc81ffad"
BLENDER_MIRRORS = (BLENDER_DIR,
    "https://mirrors.ocf.berkeley.edu/blender/release/Blender4.5/",
    "https://mirror.clarkson.edu/blender/release/Blender4.5/",
    "https://ftp.halifax.rwth-aachen.de/blender/release/Blender4.5/",
    "https://ftp.nluug.nl/pub/graphics/blender/release/Blender4.5/")

def blender(dest):
    name = f"blender-{BLENDER_VER}-linux-x64.tar.xz"
    tar = dest / "dl" / name; tar.parent.mkdir(parents=True, exist_ok=True)
    if tar.exists() and hashlib.sha256(tar.read_bytes()).hexdigest() != BLENDER_SHA: tar.unlink()
    for base in BLENDER_MIRRORS:
        if tar.exists(): break
        try:
            data = get(base + name, tries=2)
        except Exception as e:
            print("mirror failed", base, e, flush=True); continue
        if hashlib.sha256(data).hexdigest() == BLENDER_SHA:
            tar.write_bytes(data); print("fetched", base + name, len(data), "bytes", BLENDER_SHA, flush=True)
        else:
            print("checksum mismatch from", base, flush=True)
    if not tar.exists(): sys.exit("Blender could not be downloaded from any official mirror")
    ver = BLENDER_VER
    out = dest / "blender"
    if not out.exists():
        with tarfile.open(tar) as t: t.extractall(dest / "dl", filter="data")
        (dest / "dl" / tar.name[:-7]).rename(out)
    print("BLENDER", ver, out / "blender", flush=True)
    return out / "blender"

def mpfb_zip(dest):
    data = json.loads(get(EXT_API))
    rows = data.get("data", data) if isinstance(data, dict) else data
    row = next(r for r in rows if r.get("id") == "mpfb")
    print("MPFB", row.get("version"), row.get("archive_url"), flush=True)
    z = save(row["archive_url"], dest / "dl" / f"mpfb-{row.get('version')}.zip")
    want = (row.get("archive_hash") or "").split(":")[-1]
    if want and hashlib.sha256(z.read_bytes()).hexdigest() != want: sys.exit("MPFB checksum mismatch")
    return z

def packs(dest):
    found = {}
    pages = links(PACKS_PAGE)
    for pack in PACKS:
        zips = [u for u in pages if pack in u.lower() and u.lower().endswith(".zip")]
        if not zips:
            detail = [u for u in pages if pack in u.lower() and u.lower().endswith(".html")]
            for d in detail: zips += [u for u in links(d) if u.lower().endswith(".zip")]
        cc0 = [u for u in zips if "cc0" in u.lower()] or zips
        if not cc0: sys.exit(f"Asset pack {pack} not found on the official page")
        found[pack] = save(cc0[0], dest / "packs" / cc0[0].rsplit("/", 1)[1])
    return found

def rhubarb(dest):
    z = save(RHUBARB, dest / "dl" / "rhubarb.zip")
    out = dest / "rhubarb"
    if not out.exists():
        with zipfile.ZipFile(z) as f: f.extractall(dest / "dl" / "rhubarb-x")
        exe = next((dest / "dl" / "rhubarb-x").rglob("rhubarb"))
        shutil.move(str(exe.parent), out); (out / "rhubarb").chmod(0o755)
    print("RHUBARB", subprocess.check_output([str(out / "rhubarb"), "--version"]).decode().strip(), flush=True)
    return out / "rhubarb"

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--dest", type=pathlib.Path, required=True)
    a.add_argument("--render-only", action="store_true", help="Blender and Rhubarb only (render shards)")
    a = a.parse_args()
    a.dest.mkdir(parents=True, exist_ok=True)
    result = {"blender": str(blender(a.dest)), "rhubarb": str(rhubarb(a.dest))}
    if not a.render_only:
        result.update(mpfb=str(mpfb_zip(a.dest)), packs={k: str(v) for k, v in packs(a.dest).items()})
    (a.dest / "tools.json").write_text(json.dumps(result, indent=2)); print(json.dumps(result, indent=2))
