#!/usr/bin/env python3
# Author: Banh Vinh (@apacheservices68)
"""
12262026 Draws the app icon and writes every format of it to assets/icons/:

    app.svg     the drawing
    app.png     512 px: windows and launchers on Linux
    app.ico     Windows: 16 to 256 px, the small ones with a larger, simpler drawing
    app.icns    macOS: 16 to 1024 px, on Apple's grid (824 px body in a 1024 px canvas, soft shadow)

    python scripts/make_icon.py

The idea: a play button cut in two by one straight cut. Change the numbers here, never the files.
"""
import io
import math
import os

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


def cut_play_button(left: float, right: float, half: float, gap: float, slant: float, rounding: float):
    """The two pieces of a play triangle, as corner points. `rounding` is the outline that rounds the corners."""
    middle = 512
    # The outline adds half its width all around, so the shape itself is drawn that much smaller
    inset = rounding / 2
    slope = half / (right - left)
    spread = inset * math.hypot(1, slope)
    x0, x1 = left + inset, right - inset * math.hypot(1, 1 / slope)
    top = lambda x: middle - (half - slope * (x - left)) + spread
    cut_x = left + (right - left) * 0.52

    def meet(shift: float, upper: bool):
        """Where the cut, moved sideways by `shift`, meets the upper or the lower edge."""
        # The cut: x = cut_x + shift - slant * (y - middle); the edges: y = middle -+ (half - slope * (x - left) - spread)
        sign = -1 if upper else 1
        reach = half - spread + slope * left
        x = (cut_x + shift - slant * sign * reach) / (1 - slant * sign * slope)
        return x, middle + sign * (reach - slope * x)

    side = (gap / 2 + inset) * math.hypot(1, slant)
    big = [(x0, top(x0)), meet(-side, True), meet(-side, False), (x0, 1024 - top(x0))]
    small = [meet(side, True), (x1, middle), meet(side, False)]
    return big, small


def shape(points, paint: str, rounding: float, extra: str = "") -> str:
    text = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return (f'<polygon points="{text}" fill="{paint}" stroke="{paint}" stroke-width="{rounding:g}" '
            f'stroke-linejoin="round"{extra}/>')


def drawing(small: bool = False, radius: float = 224) -> str:
    rounding = 40 if small else 64
    if small:
        pieces = cut_play_button(236, 872, 350, 76, 0.42, rounding)
    else:
        pieces = cut_play_button(262, 846, 324, 50, 0.42, rounding)
    shadow = ""
    if not small:
        for grow, drop in ((36, 26), (20, 20), (6, 14)):
            for points in pieces:
                moved = [(x, y + drop) for x, y in points]
                shadow += shape(moved, "#04134a", rounding + grow, ' opacity="0.10"') + "\n  "
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">
  <!-- Author: Banh Vinh (@apacheservices68). Made by scripts/make_icon.py -->
  <defs>
    <linearGradient id="back" gradientUnits="userSpaceOnUse" x1="260" y1="0" x2="764" y2="1024">
      <stop offset="0" stop-color="#4a9dff"/><stop offset="0.45" stop-color="#2468ea"/><stop offset="1" stop-color="#122f9c"/>
    </linearGradient>
    <linearGradient id="white" gradientUnits="userSpaceOnUse" x1="300" y1="220" x2="560" y2="800">
      <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#d3e4ff"/>
    </linearGradient>
    <linearGradient id="orange" gradientUnits="userSpaceOnUse" x1="640" y1="380" x2="740" y2="680">
      <stop offset="0" stop-color="#ffc84f"/><stop offset="1" stop-color="#ff7d1c"/>
    </linearGradient>
  </defs>
  <rect width="1024" height="1024" rx="{radius:g}" fill="url(#back)"/>
  {shadow}{shape(pieces[0], "url(#white)", rounding)}
  {shape(pieces[1], "url(#orange)", rounding)}
</svg>
'''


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


if __name__ == "__main__":
    main()
