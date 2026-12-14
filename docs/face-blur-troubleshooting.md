<!-- Author: Banh Vinh (@apacheservices68) -->
# Face blur: blur spreads to the chest / flickers

Notes for when a similar video shows up again. No sample data is stored in the repo.

## What was found (fixed in 1.0.44)
- BlazeFace and YuNet both score weakly on the chest and on face-like patterns (e.g. a flower print on a bedsheet).
- The old rule let two weak scores "agree", and an accepted box was kept as the reference for the next frame, so a weak box confirmed itself and flickered.
- Fix (`app/ai/detectors.py`, constants in `app/core/constants.py`): a box is strong, fair or weak. YuNet strong score is 0.85. A fair box counts only when the frame has no strong box. A weak box is kept only when it continues a face tracked for a few frames (`AI_TRACK_MIN_TRUST`).

## If blur still reaches the chest
Two possible causes, check in this order:
1. False box with a high score: dump the raw BlazeFace/YuNet candidates per frame, replay `CombinedFaceDetector.detect_boxes`, and look at the score and size of the chest boxes. Next step: geometry rules (a box below a stronger face in the same frame, or of a similar size to it, is dropped).
2. Right face box, but the blurred area is dragged down: caused by the hold (`AI_FACE_TRACK_HOLD_FRAMES`, 45) and optical-flow tracking when the face bends or turns. Next step: cap the held box to the confirmed face size and stop it drifting far from the last confirmed position.

Measure per frame with `AIPipeline.process_frame`: count changed pixels and the lowest changed row; compare with the face position.
