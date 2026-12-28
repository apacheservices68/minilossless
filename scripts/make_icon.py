#!/usr/bin/env python3
# Author: Banh Vinh (@apacheservices68)
"""
12262026 Draws the app icon and writes every format of it to assets/icons/:

    app.svg     the drawing
    app.png     512 px: windows and launchers on Linux
    app.ico     Windows: 16 to 256 px, the small ones with a larger, simpler drawing
    app.icns    macOS: 16 to 1024 px, on Apple's grid (824 px body in a 1024 px canvas, soft shadow)

    python scripts/make_icon.py

    android/    with --android FOLDER: the launcher drawables of the Android app

The idea: V for Vinh, Viktor and video, a play button between its arms, one straight cut through the right arm.
Change the numbers here, never the files.
"""
import io
import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageFilter
from PyQt6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PyQt6.QtGui import QGuiApplication, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "icons")
SMALL = 32  # up to this size the simpler drawing is used
WINDOWS_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
MAC_SIZES = (16, 32, 64, 128, 256, 512, 1024)
MAC_BODY = 824
MAC_RADIUS = 185 / 824 * 1024


def cut_letter(gap: float, rounding: float):
    """The V as corner points: in two pieces, or in one when the gap is closed. `rounding` is the outline that rounds the corners."""
    top, notch, foot = 236, 668, 848
    # 12262026 x of the inner and the outer edge of the right arm at a height
    inner = lambda y: 512 + (notch - y) * 184 / (notch - top)
    outer = lambda y: 596 + (foot - y) * 284 / (foot - top)
    left = [(596, foot), (428, foot), (144, top), (328, top), (512, notch)]
    if gap <= 0:
        return [left + [(inner(top), top), (outer(top), top)]]
    slope = -0.58
    # 12262026 The outline covers half of its width on both sides of the cut
    half = (gap + rounding) / 2 * math.hypot(1, slope)

    def meet(edge, shift: float):
        """Where the cut, moved down by `shift`, meets an edge (a straight line, given by its x at a height)."""
        lean = edge(1) - edge(0)
        y = (534 + shift + slope * (edge(0) - 552)) / (1 - slope * lean)
        return edge(y), y

    return [left + [meet(inner, half), meet(outer, half)],
            [meet(inner, -half), (inner(top), top), (outer(top), top), meet(outer, -half)]]


def play_button(small: bool):
    return [(436, 216), (436, 416), (606, 316)] if small else [(454, 240), (454, 404), (596, 322)]


def shape(points, paint: str, rounding: float, extra: str = "") -> str:
    text = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return (f'<polygon points="{text}" fill="{paint}" stroke="{paint}" stroke-width="{rounding:g}" '
            f'stroke-linejoin="round"{extra}/>')


BACK = ("#2a3f9c", "#141d5e")
ORANGE = ("#ffc13d", "#ff9a1a")
ROUND_LETTER, ROUND_PLAY = 20, 32


def drawing(small: bool = False, radius: float = 224, gap: float = 44) -> str:
    # 12262026 In the smallest sizes the cut would only be a blur
    pieces = cut_letter(0 if small else gap, ROUND_LETTER)
    grow = 'transform="translate(512 542) scale(1.12) translate(-512 -542)"' if small else ""
    letter = "\n    ".join(shape(points, "#ffffff", ROUND_LETTER) for points in pieces)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">
  <!-- Author: Banh Vinh (@apacheservices68). Made by scripts/make_icon.py -->
  <defs>
    <linearGradient id="back" gradientUnits="userSpaceOnUse" x1="512" y1="0" x2="512" y2="1024">
      <stop offset="0" stop-color="{BACK[0]}"/><stop offset="1" stop-color="{BACK[1]}"/>
    </linearGradient>
    <linearGradient id="orange" gradientUnits="userSpaceOnUse" x1="512" y1="230" x2="512" y2="415">
      <stop offset="0" stop-color="{ORANGE[0]}"/><stop offset="1" stop-color="{ORANGE[1]}"/>
    </linearGradient>
  </defs>
  <rect width="1024" height="1024" rx="{radius:g}" fill="url(#back)"/>
  <g {grow}>
    {letter}
    {shape(play_button(small), "url(#orange)", ROUND_PLAY)}
  </g>
</svg>
'''


def android_drawables() -> dict:
    """The adaptive icon: the 1024 px drawing lies in the visible 72 of 108 dp, a little smaller because phones cut it round."""
    def path(points, paint, rounding):
        text = "L".join(f"{x:.1f},{y:.1f}" for x, y in points)
        if len(paint) == 1:
            return (f'        <path android:pathData="M{text}Z" android:fillColor="{paint[0]}" android:strokeColor="{paint[0]}" '
                    f'android:strokeWidth="{rounding}" android:strokeLineJoin="round" />\n')
        colors = "".join(f'<aapt:attr name="android:{name}">{gradient(paint, 230, 415)}</aapt:attr>' for name in ("fillColor", "strokeColor"))
        return f'        <path android:pathData="M{text}Z" android:strokeWidth="{rounding}" android:strokeLineJoin="round">{colors}</path>\n'

    def gradient(colors, top, bottom):
        return (f'<gradient android:type="linear" android:startX="512" android:startY="{top}" android:endX="512" android:endY="{bottom}">'
                f'<item android:offset="0" android:color="{colors[0].upper()}" /><item android:offset="1" android:color="{colors[1].upper()}" /></gradient>')

    def file(body, scale=1.0):
        size = 72 / 1024 * scale
        return ('<?xml version="1.0" encoding="utf-8"?>\n<!-- Author: Banh Vinh (@apacheservices68) -->\n'
                '<vector xmlns:android="http://schemas.android.com/apk/res/android" xmlns:aapt="http://schemas.android.com/aapt"\n'
                '    android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">\n'
                '    <!-- 12262026 Made by scripts/make_icon.py of the desktop app -->\n'
                f'    <group android:translateX="{54 - 512 * size:g}" android:translateY="{54 - (512 if scale == 1 else 530) * size:g}" '
                f'android:scaleX="{size:g}" android:scaleY="{size:g}">\n{body}    </group>\n</vector>\n')

    letter = cut_letter(44, ROUND_LETTER)
    back = f'        <path android:pathData="M-256,-256h1536v1536h-1536z"><aapt:attr name="android:fillColor">{gradient(BACK, 0, 1024)}</aapt:attr></path>\n'
    white = "".join(path(points, ("#FFFFFF",), ROUND_LETTER) for points in letter)
    return {"background": file(back),
            "foreground": file(white + path(play_button(False), ORANGE, ROUND_PLAY), 0.9),
            "monochrome": file(white + path(play_button(False), ("#FFFFFF",), ROUND_PLAY), 0.9)}


def render(svg: str, size: int) -> Image.Image:
    """Drawn four times larger and reduced: smoother edges than Qt alone at small sizes."""
    image = QImage(size * 4, size * 4, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(svg.encode("utf-8")).render(painter, QRectF(image.rect()))
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return Image.open(io.BytesIO(bytes(buffer.data()))).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)


def mac_picture(size: int) -> Image.Image:
    small = size <= SMALL
    body_size = round(size * (0.9 if small else MAC_BODY / 1024))
    body = render(drawing(small, MAC_RADIUS), body_size)
    canvas = Image.new("RGBA", (size, size))
    place = (size - body_size) // 2
    if not small:
        shade = Image.new("RGBA", (size, size))
        shade.paste((0, 0, 0, 77), (place, place + round(size * 0.012)), body.getchannel("A").point(lambda a: a * 77 // 255))
        canvas = shade.filter(ImageFilter.GaussianBlur(size * 0.012))
    canvas.alpha_composite(body, (place, place))
    return canvas


def main():
    app = QGuiApplication([])
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "app.svg"), "w", encoding="utf-8", newline="\n") as file:
        file.write(drawing())
    render(drawing(), 512).save(os.path.join(OUT, "app.png"), optimize=True)
    windows = [render(drawing(size <= SMALL), size) for size in WINDOWS_SIZES]
    windows[-1].save(os.path.join(OUT, "app.ico"), sizes=[(s, s) for s in WINDOWS_SIZES], append_images=windows[:-1])
    mac = [mac_picture(size) for size in MAC_SIZES]
    mac[-1].save(os.path.join(OUT, "app.icns"), append_images=mac[:-1])
    app.quit()
    if "--android" in sys.argv:
        folder = sys.argv[sys.argv.index("--android") + 1]
        for name, text in android_drawables().items():
            with open(os.path.join(folder, f"ic_launcher_{name}.xml"), "w", encoding="utf-8", newline="\n") as file:
                file.write(text)


if __name__ == "__main__":
    main()
