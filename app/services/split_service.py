# Author: Banh Vinh (@apacheservices68)
"""12232026 Divide a video into a number of parts of about the same length."""
import math

MIN_PART = 0.1  # seconds


def split_evenly(duration: float, count: int, keyframes=()) -> list[dict]:
    """
    `count` segments that follow each other from 0 to the end; [] when the parts would be too short.

    A cut without encoding starts at the keyframe before the asked time, so a part would repeat up to some seconds of the
    part before it. With `keyframes` every cut is moved to the nearest one. Too few of them: the cuts stay where they are.
    """
    if count < 1 or duration / count < MIN_PART:
        return []
    cuts = [round(duration * i / count, 3) for i in range(1, count)]
    # Rounded up to the milliseconds of the table: just before the keyframe FFmpeg would go back to the one before
    usable = [t for t in (math.ceil(k * 1000 - 1e-6) / 1000 for k in keyframes) if MIN_PART <= t <= duration - MIN_PART]
    if usable:
        near = sorted({min(usable, key=lambda t: abs(t - cut)) for cut in cuts})
        if len(near) == len(cuts):
            cuts = near
    edges = [0.0, *cuts, duration]
    return [{"start": start, "end": end} for start, end in zip(edges, edges[1:])]
