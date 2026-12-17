"""Run inside Blender: install MPFB from the official zip and load the CC0 asset packs into MPFB's data.
blender -b --factory-startup --python install_mpfb.py -- --tools ~/studio-tools/tools.json
"""
import bpy, addon_utils, argparse, json, pathlib, sys, zipfile, importlib
a = argparse.ArgumentParser(); a.add_argument("--tools", type=pathlib.Path, required=True)
a = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
tools = json.loads(a.tools.read_text())
bpy.ops.extensions.package_install_files(filepath=tools["mpfb"], repo="user_default", enable_on_install=True)
bpy.ops.wm.save_userpref()
mod = next(m for m in ("bl_ext.user_default.mpfb", "bl_ext.blender_org.mpfb") if importlib.util.find_spec(m))
print("MPFB module", mod, flush=True)
LocationService = importlib.import_module(mod + ".services.locationservice").LocationService
data = pathlib.Path(LocationService.get_user_data()); data.mkdir(parents=True, exist_ok=True)
print("MPFB user data", data, flush=True)
pack_ops = [o for o in dir(bpy.ops.mpfb) if "pack" in o.lower()]
print("MPFB pack operators", pack_ops, flush=True)
for name, z in tools["packs"].items():
    with zipfile.ZipFile(z) as f:
        names = f.namelist()
        # Packs are rooted either at the data dir or one folder above it ("data/...").
        strip = "data/" if all(n.startswith("data/") for n in names if not n.endswith("/")) else ""
        for n in names:
            if n.endswith("/") or ".." in pathlib.PurePosixPath(n).parts: continue
            target = data / n[len(strip):]
            target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(f.read(n))
    print("pack", name, len(names), "entries", flush=True)
for sub in ("clothes", "eyes", "eyebrows", "eyelashes", "hair", "teeth", "targets", "skins", "rigs", "faceunits", "visemes"):
    p = data / sub
    print("data", sub, sum(1 for _ in p.rglob("*")) if p.exists() else 0, flush=True)
