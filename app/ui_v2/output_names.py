# Author: Banh Vinh (@apacheservices68)
"""
12222026 Output names with the tool and the time: <name>_Crop_12_22_26_14_05_09.mp4.

The v1 tabs build a fixed name (<name>_cropped.mp4) inside the method that starts the export, so a second export
replaces the first one. While such a method runs inside `dated_output(module, "CropWorker", "Crop", source)`, the worker it
makes gets a dated name instead; the v1 files are not changed.
"""
import os
from contextlib import contextmanager
from datetime import datetime

TIME_FORMAT = "%m_%d_%y_%H_%M_%S"


def dated_path(source: str, tool: str, ext: str = None) -> str:
    """<source name>_<tool>_mm_dd_yy_HH_MM_SS next to the source; `ext` when the output has another extension."""
    base, source_ext = os.path.splitext(source)
    ext = source_ext if ext is None else ext
    stem = f"{base}_{tool}_{datetime.now().strftime(TIME_FORMAT)}"
    path, number = stem + ext, 2
    while os.path.exists(path):  # 12222026 Two exports within one second
        path, number = f"{stem}_{number}{ext}", number + 1
    return path


@contextmanager
def dated_output(module, worker_name: str, tool: str, source: str, attribute: str = "output_path"):
    """Inside the block, the workers that `module` makes write to a dated file. `attribute` holds the path."""
    original = getattr(module, worker_name)

    def make(*args, **kwargs):
        worker = original(*args, **kwargs)
        planned = getattr(worker, attribute)
        setattr(worker, attribute, dated_path(source, tool, os.path.splitext(planned)[1] if planned else None))
        return worker

    setattr(module, worker_name, make)
    try:
        yield
    finally:
        setattr(module, worker_name, original)
