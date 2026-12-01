"""9:16 layout selection and ffmpeg filtergraph generation (pure functions).

* FACECAM_STACK: the streamer's webcam overlay on top, gameplay below.
* CENTER_CROP:   (chosen in the settings only) a 9:16 column, around the face when there is one.
* BLUR_BACKGROUND: no webcam → full frame over a blurred, zoomed copy of itself.
"""

from __future__ import annotations

from dataclasses import dataclass

from vicecut.domain.models import LayoutKind

OUT_W, OUT_H = 1080, 1920
FACECAM_H = 672
GAMEPLAY_H = OUT_H - FACECAM_H
CAM_BORDER = 0.03  # share of the webcam box left out on each side: its frame, not the camera


@dataclass(frozen=True, slots=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def area(self) -> int:
        return self.w * self.h

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


@dataclass(frozen=True, slots=True)
class FrameSize:
    width: int
    height: int

    @property
    def area(self) -> int:
        return self.width * self.height


@dataclass(frozen=True, slots=True)
class Cam:
    """The webcam overlay and the face in it, in the frame's pixels."""

    box: Rect
    face: Rect


def choose_layout(cam: Cam | None, forced: LayoutKind | None) -> LayoutKind:
    """The webcam on top when the video has one; otherwise the whole frame over a blurred copy."""
    if forced is LayoutKind.FACECAM_STACK and cam is None:
        return LayoutKind.BLUR_BACKGROUND
    if forced is not None:
        return forced
    return LayoutKind.BLUR_BACKGROUND if cam is None else LayoutKind.FACECAM_STACK


def filtergraph(layout: LayoutKind, frame: FrameSize, cam: Cam | None) -> str:
    """ffmpeg -filter_complex graph reading [in] and producing [v] at 1080x1920."""
    if layout is LayoutKind.FACECAM_STACK and cam is not None:
        return _facecam_stack(frame, cam)
    if layout is LayoutKind.CENTER_CROP:
        return _center_crop(frame, cam.face if cam is not None else None)
    return _blur_background()


def cam_crop(cam: Cam) -> Rect:
    """The part of the webcam shown in the top panel: the panel's shape, as large as fits inside
    the box (less its decorative border), centred on the face."""
    aspect = OUT_W / FACECAM_H
    inset_x, inset_y = cam.box.w * CAM_BORDER, cam.box.h * CAM_BORDER
    left, top = cam.box.x + inset_x, cam.box.y + inset_y
    room_w, room_h = cam.box.w - 2 * inset_x, cam.box.h - 2 * inset_y
    width, height = min(room_w, room_h * aspect), min(room_h, room_w / aspect)
    x = _clamp(cam.face.cx - width / 2, left, left + room_w - width)
    y = _clamp(cam.face.cy - height / 2, top, top + room_h - height)
    return Rect(_even(x), _even(y), _even(width), _even(height))


def _facecam_stack(frame: FrameSize, cam: Cam) -> str:
    crop = cam_crop(cam)
    game_w = _even(min(frame.width, frame.height * OUT_W / GAMEPLAY_H))
    game_x = _even((frame.width - game_w) / 2)
    return (
        "[in]split=2[cam][game];"
        f"[cam]crop={crop.w}:{crop.h}:{crop.x}:{crop.y},scale={OUT_W}:{FACECAM_H},setsar=1[top];"
        f"[game]crop={game_w}:{_even(frame.height)}:{game_x}:0,"
        f"scale={OUT_W}:{GAMEPLAY_H},setsar=1[bottom];"
        "[top][bottom]vstack=inputs=2[v]"
    )


def _center_crop(frame: FrameSize, face: Rect | None) -> str:
    crop_w = _even(min(frame.width, frame.height * 9 / 16))
    centre = face.cx if face is not None else frame.width / 2
    x = _even(_clamp(centre - crop_w / 2, 0, frame.width - crop_w))
    return f"[in]crop={crop_w}:{_even(frame.height)}:{x}:0,scale={OUT_W}:{OUT_H},setsar=1[v]"


def _blur_background() -> str:
    return (
        "[in]split=2[bg][fg];"
        f"[bg]scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,"
        f"crop={OUT_W}:{OUT_H},boxblur=20:2[blurred];"
        f"[fg]scale={OUT_W}:-2[front];"
        "[blurred][front]overlay=(W-w)/2:(H-h)/2,setsar=1[v]"
    )


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _even(value: float) -> int:
    return max(2, int(value) // 2 * 2)


def hook_center_y(layout: LayoutKind, frame: FrameSize) -> int:
    """Where the on-screen title goes so it never covers the streamer's face.

    * FACECAM_STACK: just below the seam, on top of the gameplay (the cam is above).
    * BLUR_BACKGROUND: middle of the blurred band above the video.
    * CENTER_CROP: near the top edge (the face sits in the middle of the frame).
    """
    if layout is LayoutKind.FACECAM_STACK:
        return FACECAM_H + 150
    if layout is LayoutKind.BLUR_BACKGROUND and frame.width > 0:
        band = (OUT_H - OUT_W * frame.height / frame.width) / 2
        if band >= 260:
            return int(band * 0.55)
    return 300


def caption_top(layout: LayoutKind, frame: FrameSize) -> int | None:
    """BLUR_BACKGROUND: start captions just under the video, in the blurred band, so they
    never sit on the game's own subtitles/HUD at the bottom of the frame. Other layouts keep
    the style's bottom margin (None)."""
    if layout is not LayoutKind.BLUR_BACKGROUND or frame.width <= 0:
        return None
    video_bottom = (OUT_H + OUT_W * frame.height / frame.width) / 2
    return int(video_bottom + 40) if OUT_H - video_bottom >= 360 else None
