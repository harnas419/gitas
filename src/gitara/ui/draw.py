"""Rysowanie w skali ekranu (ostre na ekranach Retina).

Cały interfejs jest projektowany w „punktach" (układ 1280×780), a rysowany w prawdziwych
pikselach: SCALE = ile pikseli przypada na punkt (na MacBooku zwykle 2, przy powiększonym
oknie więcej). Funkcje mają te same nazwy i argumenty co w OpenCV, więc w modułach
interfejsu wystarczy `from . import draw as cv2`. Współrzędne przeliczamy z dokładnością
do 1/16 piksela (parametr `shift` w OpenCV) – krzywe i ikony są gładkie, nie „schodkowe".
Wszystko, czego tu nie ma (stałe, GaussianBlur, imwrite…), pochodzi wprost z OpenCV.
"""

from __future__ import annotations

import cv2 as _cv2
import numpy as np

SCALE = 1.0
_SHIFT = 4
_F = 1 << _SHIFT


def set_scale(s: float) -> None:
    global SCALE
    SCALE = float(s)


def px(v: float) -> int:
    """Punkty → piksele (zaokrąglone)."""
    return int(round(v * SCALE))


def _p(pt) -> tuple[int, int]:
    return int(round(pt[0] * SCALE * _F)), int(round(pt[1] * SCALE * _F))


def _th(t: int) -> int:
    return t if t < 0 else max(1, int(round(t * SCALE)))


def _pts(pts) -> list[np.ndarray]:
    return [np.round(np.asarray(p, np.float64) * SCALE * _F).astype(np.int32) for p in pts]


def line(img, p1, p2, color, thickness=1, lineType=_cv2.LINE_8, shift=0):  # noqa: N803
    _cv2.line(img, _p(p1), _p(p2), color, _th(thickness), lineType, _SHIFT)


def circle(img, center, radius, color, thickness=1, lineType=_cv2.LINE_8, shift=0):  # noqa: N803
    _cv2.circle(img, _p(center), int(round(radius * SCALE * _F)), color, _th(thickness),
                lineType, _SHIFT)


def ellipse(img, center, axes, angle, startAngle, endAngle, color, thickness=1,  # noqa: N803
            lineType=_cv2.LINE_8, shift=0):
    ax = (int(round(axes[0] * SCALE * _F)), int(round(axes[1] * SCALE * _F)))
    _cv2.ellipse(img, _p(center), ax, angle, startAngle, endAngle, color, _th(thickness),
                 lineType, _SHIFT)


def rectangle(img, p1, p2, color, thickness=1, lineType=_cv2.LINE_8, shift=0):  # noqa: N803
    _cv2.rectangle(img, (px(p1[0]), px(p1[1])), (px(p2[0]), px(p2[1])), color, _th(thickness),
                   lineType)


def polylines(img, pts, isClosed, color, thickness=1, lineType=_cv2.LINE_8, shift=0):  # noqa: N803
    _cv2.polylines(img, _pts(pts), isClosed, color, _th(thickness), lineType, _SHIFT)


def fillPoly(img, pts, color, lineType=_cv2.LINE_8, shift=0):  # noqa: N802, N803
    _cv2.fillPoly(img, _pts(pts), color, lineType, _SHIFT)


def canvas(h: float, w: float, color) -> np.ndarray:
    """Nowy obraz o rozmiarze w punktach (w pikselach: × SCALE)."""
    img = np.empty((px(h), px(w), 3), np.uint8)
    if color is not None:
        img[:, :] = np.asarray(color, np.uint8)
    return img


def region(img: np.ndarray, x0, y0, x1, y1) -> np.ndarray:
    """Wycinek obrazu podany w punktach."""
    return img[max(0, px(y0)):max(0, px(y1)), max(0, px(x0)):max(0, px(x1))]


def __getattr__(name):          # stałe i pozostałe funkcje – prosto z OpenCV
    return getattr(_cv2, name)
