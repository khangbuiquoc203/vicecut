# numpy and PIL

Researched 2026-12-04. Installed: numpy 2.5.5. Pillow is **not** a ViceCut dependency.

## 1. How ViceCut uses it today

**PIL**: not used by the app. Only `python/scripts/make_brand_assets.py:3-16` (run with
`uv run --with pillow --with numpy`), a maintainer script that stays in Python (ADR-001). Nothing to port.

**numpy** (three adapters, no domain/application use):

1. webcam_overlay.py (whole module typed with `NDArray[np.bool_]`, :15-20)
   - `persistent_edges` (:30-35): `np.mean(np.stack(edges), axis=0) >= 0.8` (share of frames where a
     pixel is an edge).
   - `overlay_box` (:38-52): `persistent.astype(np.uint8)` for OpenCV connected components.
   - `outside_share` (:55-60): `copy()`, slice assignment `outside[y:y+h, x:x+w] = False`,
     `outside.sum() / (size - box.area)`.
   - `_outlined` (:68-77): four band slices with `.any(axis=0|1)` then `.sum()`; ratio against the
     box perimeter `2 * (w + h)`, threshold 0.5.
2. webcam.py:73-78: `np.ones((3, 3), np.uint8)` dilation kernel; `> 0` to a bool mask.
3. vocals.py:87-103 (optional Demucs path)
   - `_read_wav`: `np.frombuffer(frames, int16).astype(float32) / 32768.0`, `reshape(-1, ch).T`,
     `ascontiguousarray` -> handed to `torch.from_numpy`.
   - `_write_mono_wav`: peak normalise to -1 dBFS: `(samples / peak * 0.89 * 32767).astype(int16)`.
4. Indirectly: OpenCV frames are numpy arrays (`frame.shape[:2]`), faster-whisper uses numpy inside.

## 2. Rust options

| Crate | Version / date | Licence | Fit |
|---|---|---|---|
| `ndarray` | 0.17.2, 2026-01-10 | MIT OR Apache-2.0 | n-d arrays, slicing (`s![..]`), `mean_axis`, `fold_axis`, `mapv`; pure Rust, all targets |
| `image` | 0.25.10, 2026-03-10 | MIT OR Apache-2.0 | `GrayImage`/`RgbImage` buffers, resize, JPEG encode |
| `imageproc` | 0.27.0, 2026-06-02 | MIT | works on `image` buffers (Canny, dilate, connected components) |
| plain `Vec<bool>` + width/height | std | n/a | enough for 2-D masks of 640x360 |
| `hound` | (not checked) | | WAV read/write; only if Demucs is ported |

## 3. Recommendation

No numpy-like crate is needed. Represent masks as a small `BoolMask { width, height, data: Vec<bool> }`
(or `image::GrayImage` for interop with imageproc) in `vicecut-adapters::media::webcam_overlay`, with
the four operations written as loops: per-pixel count over frames compared as
`count as f64 / n as f64 >= 0.8` (the float comparison numpy's `mean` makes; an integer shortcut
could disagree at the boundary), rectangle clear, row/column `any` over bands, sum. ~80 lines, easily unit-tested, and keeps the
module under 250 lines. Use `ndarray` only if Demucs is ported natively (it will not be: torch stays
in a Python helper, see `faster-whisper.md`), so the vocals WAV code moves with that helper.

Parity risk: **low**. Masks are booleans and counts are integers; the only float is the share
(`mean`), where numpy computes `sum / n` in float64, same as Rust `f64`. Slicing semantics must match
numpy's clamping at the array edge (`box.y + box.h - _BAND - 1` can go negative in Python and then
means "from the end"! `persistent[-k:...]`): reproduce Python's negative-index behaviour or prove the
box is always at least `_BAND + 1` pixels tall (`_fits` requires the box to be >= 2x the face area,
so it is in practice; add a test). Detection: recorded cases of `(edge masks, face) -> (persistent,
box, outside_share)` produced by the Python code from real frames; exact equality.

Fallback: none needed.

Open question: none.
