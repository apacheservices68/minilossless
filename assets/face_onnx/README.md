<!-- Author: Banh Vinh (@apacheservices68) -->
# Face models in ONNX format

The same models as in `assets/models/`, converted so `onnxruntime` can run them (faster than MediaPipe and OpenCV on
the processor). Used by `app/ai/onnx_faces.py`; when they cannot be loaded the originals are used.

| File | Made from | License |
|---|---|---|
| `face_detector.onnx` | MediaPipe BlazeFace short range (`face_detector.tflite`) | Apache 2.0 |
| `face_landmarks.onnx` | `face_landmarks_detector.tflite` inside MediaPipe `face_landmarker.task` | Apache 2.0 |
| `yunet.onnx` | OpenCV Zoo `face_detection_yunet_2023mar.onnx`, input height and width made free | MIT |

Conversion, in a separate environment with `tensorflow-cpu` and `tf2onnx`:

```
unzip face_landmarker.task
python -m tf2onnx.convert --tflite face_detector.tflite --output face_detector.onnx --opset 16
python -m tf2onnx.convert --tflite face_landmarks_detector.tflite --output face_landmarks.onnx --opset 16
```

For YuNet: give the input dimensions 2 and 3 names instead of 640 with the `onnx` package, give dimension 1 of
every output a name and drop `graph.value_info`.
