"""Kevin's PC runner sets GOLDCANDLE_CYCLES_DEVICE=CUDA (GTX 1060 through WSL2) in the runner's .env file.
GitHub's runners leave it unset and render on the CPU; any GPU problem also falls back to the CPU."""
import os
import bpy


def use_gpu(scene, tag="STUDIO"):
    gpu = os.environ.get('GOLDCANDLE_CYCLES_DEVICE', '').upper()
    if gpu not in ('CUDA', 'OPTIX'): return False
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = gpu; prefs.get_devices()
        for d in prefs.devices: d.use = d.type == gpu
        if any(d.use for d in prefs.devices):
            scene.cycles.device = 'GPU'; print(f'{tag}: rendering on {gpu}', [d.name for d in prefs.devices if d.use], flush=True)
            return True
        print(f'{tag}: no {gpu} device found, CPU render', flush=True)
    except Exception as e:
        print(f'{tag}: GPU setup failed ({e}), CPU render', flush=True)
    return False
