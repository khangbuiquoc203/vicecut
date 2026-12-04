# OpenCV (cv2)

Researched 2026-12-04. Installed: opencv-python-headless 4.14.0.94 (pyproject pins `>=4.9,<5`).

## 1. How ViceCut uses it today

Three modules, all imported lazily.

**Face detection, YuNet** (adapters/media/faces.py:15-44)
- Model `face_model/face_detection_yunet_2023mar.onnx` (MIT, `LICENSE.yunet`), `MIN_SCORE = 0.7`.
- `cv2.FaceDetectorYN.create(model, "", (width, height), 0.7)` re-created when the frame size
  changes; `detect(frame)` on a BGR frame; keeps `row[:4]` (x, y, w, h) as ints. NMS threshold and
  top-k are OpenCV defaults (0.3 / 5000 in `objdetect/face.hpp`; verify).
- ONNX inspection (onnxruntime 1.32 in `.venv`): input `input [1, 3, 640, 640]` (**fixed**), outputs
  `cls_8/16/32 [1, N, 1]`, `obj_*`, `bbox_* [1, N, 4]`, `kps_* [1, N, 10]` (N = 6400/1600/400).
- OpenCV's post-processing (`modules/objdetect/src/face_detect.cpp`, 4.x): pad the image to a
  multiple of 32 at bottom/right with zeros (`copyMakeBorder`), `blobFromImage(pad_image)` with
  default arguments (no scaling, no mean, BGR kept), per anchor `score = sqrt(clamp(cls) *
  clamp(obj))`, skip below threshold, `cx = (c + bbox0) * stride`, `cy = (r + bbox1) * stride`,
  `w = exp(bbox2) * stride`, `h = exp(bbox3) * stride`, then `dnn::NMSBoxes(boxes, scores,
  scoreThreshold, nmsThreshold, keep, 1.0, topK)`. OpenCV 4.x DNN runs the network at the padded
  frame size, ignoring the fixed 640x640 in the file.

**Frame sampling** (adapters/media/frames.py:56-78, webcam.py:56-70)
- `cv2.VideoCapture(path)`, `CAP_PROP_FRAME_COUNT`, seek with `set(CAP_PROP_POS_FRAMES, i)`, `read()`,
  `cv2.resize(frame, (W, round(h * W / w)))` (default `INTER_LINEAR`).
- frames.py: `cv2.imencode(".jpg", small, [IMWRITE_JPEG_QUALITY, 80])` -> bytes for the vision LLM
  (adapters/llm/scene.py:24, 69).
- webcam.py: 9 frames over up to 6 footage files, width 640.

**Webcam overlay finding** (webcam.py:73-78, webcam_overlay.py:38-52)
- `cv2.cvtColor(BGR2GRAY)`, `cv2.Canny(gray, 60, 150)`, `cv2.dilate(edges, np.ones((3,3)))`, `> 0`.
- `cv2.connectedComponentsWithStats(mask.astype(uint8), connectivity=8)` -> `stats[label][:4]`
  (x, y, w, h). The rest is numpy (see `numpy-pil.md`).

Wiring: `OverlayWebcamFinder()` in bootstrap/factories/rendering.py:51; `still_frames` in the scene
LLM judge.

## 2. Rust options

| Option | Version / date | Licence | Covers |
|---|---|---|---|
| `opencv` (twistedfall/opencv-rust) | 0.102.0, 2026-11-08 | MIT | everything above, same C++ code (OpenCV 4.x/5.x) |
| `ort` (pykeio) | 2.0.0-rc.15, 2026-10-19 | MIT OR Apache-2.0 | YuNet network only (ONNX Runtime 1.31) |
| `imageproc` | 0.27.0, 2026-06-02 | MIT | `edges::canny`, `morphology::dilate` + `Mask`, `region_labelling::connected_components` + `Connectivity` |
| `image` | 0.25.10, 2026-03-10 | MIT OR Apache-2.0 | resize (`imageops`), JPEG encode with quality |
| ffmpeg subprocess | n/a | n/a | frame extraction (`-ss T -i f -frames:v 1 -f rawvideo -pix_fmt bgr24`) |

**opencv crate**: needs a system OpenCV (4.x or 5.x) and libclang at build time; Windows via
vcpkg/Chocolatey, macOS via Homebrew, Linux via packages; static linking via `OPENCV_LINK_LIBS`;
cross builds via `OPENCV_CMAKE_TOOLCHAIN_FILE`. Works on all four targets but is the heaviest build
dependency of the port (CI on three OSes plus Docker arm64). Byte-for-byte same detector and Canny.

**ort + imageproc + image**: pure-Rust image ops, ONNX Runtime for YuNet. Gaps:
- The ONNX file has a fixed 640x640 input; ORT checks fixed dims, so either rewrite the input dims
  to dynamic once (metadata edit; same weights) or letterbox to 640x640 (changes detections). The
  upstream zoo's newer `2026may` variant has dynamic dims but is a different model.
- YuNet decode + NMS must be ported (~80 lines, above).
- `imageproc::canny` and OpenCV `Canny` differ (OpenCV uses Sobel 3x3 with L1 gradient by default,
  hysteresis details), so edge maps will not be bit-identical.
- `VideoCapture` seeking by frame index is replaced by time seeks through ffmpeg, so the sampled
  frames can differ by a frame or two (OpenCV's own FFmpeg backend seeks approximately too).
- `image` resize filters are not OpenCV's `INTER_LINEAR` (different rounding).

## 3. Recommendation

Start with **ort + ffmpeg frame extraction + imageproc + image**, keeping the domain logic (steady
face, overlay box, outside share) unchanged, because the outputs that matter are coarse: a webcam
`ScreenArea` (fractions of the frame) and a JPEG for an LLM. Rewrite the YuNet input dims to dynamic
(document the edit and checksum in the repo) and port the OpenCV decode/NMS exactly.

Parity risk: **medium**. What can differ: face boxes by a pixel or two (resize, float order), the
lasting-edge mask (Canny), hence borderline webcam/no-webcam decisions and layout choice; JPEG bytes
(irrelevant for parity, only sent to the LLM). Detection: record cases from real footage (the four
GTA VI videos of 2026-11-28 and a no-webcam video): input frames saved as PNG, Python outputs
(face rects per frame, persistent-edge mask, final `Webcam`). Compare in Rust on the **same decoded
frames** (removes decoder differences): faces IoU >= 0.9, final `Webcam` areas within 1 % of the
frame, same webcam/no-webcam verdict.

Fallback: the `opencv` crate behind a cargo feature (`opencv-native`) for exact parity where the
build is possible (Windows dev box, Linux x64), or call a Python helper as a subprocess for webcam
finding only.

Open question: is a changed edge detector acceptable if the final webcam verdict matches on the
recorded videos, or must `Canny` be bit-identical (which forces the `opencv` crate)?
