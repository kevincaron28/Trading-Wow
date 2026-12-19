"""Re-link image files that a copied .blend can no longer find (relative paths break when a newsroom file
moves between folders). Searches DIR (the MPFB data in Blender's user resources), then saves in place.
  blender -b file.blend --python fix_paths.py -- --search DIR
"""
import bpy, sys, os, argparse
p = argparse.ArgumentParser(); p.add_argument('--search', required=True)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
missing = lambda: [i.name for i in bpy.data.images if i.source == 'FILE' and not i.packed_file and i.filepath and not os.path.exists(bpy.path.abspath(i.filepath))]
before = missing()
if before:
    bpy.ops.file.find_missing_files(directory=a.search)
after = missing()
print("FIX PATHS missing before", len(before), "after", len(after), after[:8], flush=True)
bpy.ops.file.make_paths_absolute()
bpy.ops.wm.save_mainfile()
