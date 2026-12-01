"""A few still frames of a clip as JPEG bytes, for an AI that looks at pictures."""

from __future__ import annotations

from pathlib import Path

from vicecut.domain.errors import ExternalServiceError

JPEG_QUALITY = 80


def still_frames(clip: Path, count: int, width: int) -> list[bytes]:
    """``count`` frames spread evenly over the clip (not its first and last), ``width`` wide."""
    import cv2

    capture = cv2.VideoCapture(str(clip))
    try:
        total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        stills: list[bytes] = []
        for index in range(count):
            capture.set(cv2.CAP_PROP_POS_FRAMES, (index + 1) * total // (count + 1))
            ok, frame = capture.read()
            if not ok:
                continue
            height, frame_width = frame.shape[:2]
            small = cv2.resize(frame, (width, round(height * width / frame_width)))
            encoded, data = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
            if encoded:
                stills.append(data.tobytes())
    finally:
        capture.release()
    if not stills:
        raise ExternalServiceError(f"no frame could be read from {clip}")
    return stills
