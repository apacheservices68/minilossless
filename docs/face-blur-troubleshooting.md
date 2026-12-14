<!-- Author: Banh Vinh (@apacheservices68) -->
# Face blur: proposed fixes when blur spreads below the face or flickers

Reference for the detector and pipeline (`app/ai/detectors.py`, `app/ai/pipeline.py`, constants in `app/core/constants.py`).

## Already in place (1.0.44)
- Each candidate box is strong, fair or weak (BlazeFace 0.75 / 0.6, YuNet strong 0.85, pair sums 1.3 / 1.0).
- A fair box counts only when the frame has no strong box.
- A weak box is kept only when it continues a track with enough trust (`AI_TRACK_MIN_TRUST`); weak frames lower the trust, so a weak box cannot confirm itself.

## Fix 1: a false box with a high score (body parts, patterns)
- Geometry rule: drop a box that lies below a stronger face in the same frame, or whose size is close to that face and whose position is far from it.
- Per-clip face size: compare each box with the median size of confirmed faces; drop boxes much larger or smaller.
- Raise the strong thresholds further, or require both models to agree for boxes in the lower part of the frame.
- Tune on raw candidates: dump BlazeFace/YuNet boxes per frame, replay `CombinedFaceDetector.detect_boxes`, change one constant at a time.

## Fix 2: right face box, but the blurred area is dragged down
- Cause: the hold (`AI_FACE_TRACK_HOLD_FRAMES`, 45) and optical-flow tracking keep moving a box when the face bends or turns away.
- Cap a held box to the size of the last confirmed face.
- Stop the held box from drifting far from the last confirmed position.
- Shorten the hold when the tracked box and a new strong box disagree.

## Measuring a change
Run `AIPipeline.process_frame` on a clip and record, per frame, the number of changed pixels and the lowest changed row; compare with the face position. Keep any test clip outside the repo.
