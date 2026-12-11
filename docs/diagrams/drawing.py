"""Small, deterministic SVG/PNG renderer for the architecture diagrams."""

from html import escape
from pathlib import Path
import math

from PIL import Image, ImageDraw, ImageFont

SCALE = 2
INK = "#17324d"
MUTED = "#50647a"
BLUE = "#2367ad"
GREEN = "#137e76"
PURPLE = "#7453a2"
AMBER = "#9c6819"
LINE = "#7890a6"
PALE = "#f4f7fb"


def font_path(bold=False):
    for candidate in (
        f"/System/Library/Fonts/Supplemental/Arial{' Bold' if bold else ''}.ttf",
        f"C:/Windows/Fonts/arial{'bd' if bold else ''}.ttf",
        f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
    ):
        if Path(candidate).exists():
            return candidate
    raise RuntimeError("Install Arial or DejaVu Sans to render the diagrams")


class Drawing:
    def __init__(self, out, name, height, title, subtitle, width=1680):
        self.out, self.name = Path(out), name
        self.width, self.height = width, height
        self.im = Image.new("RGB", (width * SCALE, height * SCALE), "white")
        self.d = ImageDraw.Draw(self.im)
        self.svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title>',
            f'<desc id="desc">{escape(subtitle)}</desc>',
            '<rect width="100%" height="100%" fill="white"/>',
        ]
        self.text(40, 35, title, size=34, bold=True)
        self.text(40, 88, subtitle, size=19, color=MUTED)
        self.text(40, 124, "SOURCE REVIEW: DECEMBER 11, 2026   |   Blue/green/purple: code paths   |   Amber: planned or needs verification", size=16, color=MUTED)

    def font(self, size, bold=False):
        return ImageFont.truetype(font_path(bold), round(size * SCALE))

    def text(self, x, y, value, size=20, color=INK, bold=False, anchor="start"):
        font = self.font(size, bold)
        tw = self.d.textlength(value, font=font) / SCALE
        left = x - (tw / 2 if anchor == "middle" else tw if anchor == "end" else 0)
        if left < 0 or left + tw > self.width or y < 0 or y + size > self.height:
            raise ValueError(f"Text outside canvas: {self.name}: {value}")
        self.d.text((left * SCALE, y * SCALE), value, font=font, fill=color, anchor="lt")
        self.svg.append(
            f'<text x="{x}" y="{y}" font-family="Arial, DejaVu Sans, sans-serif" font-size="{size}" '
            f'font-weight="{700 if bold else 400}" fill="{color}" text-anchor="{anchor}" '
            f'dominant-baseline="text-before-edge">{escape(value)}</text>'
        )

    def rect(self, x, y, w, h, fill=PALE, stroke="#d6e0eb", radius=14):
        if x < 0 or y < 0 or x + w > self.width or y + h > self.height:
            raise ValueError(f"Rectangle outside canvas: {self.name}")
        self.d.rounded_rectangle((x*SCALE, y*SCALE, (x+w)*SCALE, (y+h)*SCALE),
                                radius=radius*SCALE, fill=fill, outline=stroke, width=2)
        self.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}"/>')

    def card(self, x, y, w, h, title, lines=(), color=BLUE, fill=None, size=20):
        fill = fill or {GREEN: "#eff9f6", PURPLE: "#f6f2fc", AMBER: "#fffaee"}.get(color, "#f0f6fd")
        self.rect(x, y, w, h, fill, color)
        for value, yy, fs, bold in [(title, y+17, size+2, True)] + [
            (value, y+54+i*(size+10), size, False) for i, value in enumerate(lines)
        ]:
            if self.d.textlength(value, font=self.font(fs, bold))/SCALE > w-40:
                raise ValueError(f"Text outside card: {self.name}: {value}")
            if yy + fs > y+h-12:
                raise ValueError(f"Text below card: {self.name}: {value}")
            self.text(x+20, yy, value, size=fs, bold=bold, color=color if bold else INK)

    def line(self, points, color=LINE, width=2, arrow=True, dashed=False):
        if any(x < 0 or y < 0 or x > self.width or y > self.height for x, y in points):
            raise ValueError(f"Line outside canvas: {self.name}")
        scaled = [(round(x*SCALE), round(y*SCALE)) for x, y in points]
        if dashed:
            for (ax, ay), (bx, by) in zip(scaled, scaled[1:]):
                length = math.hypot(bx-ax, by-ay)
                if not length:
                    continue
                for distance in range(0, math.ceil(length), 18*SCALE):
                    start, stop = distance/length, min(distance+10*SCALE, length)/length
                    self.d.line([(ax+(bx-ax)*start, ay+(by-ay)*start),
                                 (ax+(bx-ax)*stop, ay+(by-ay)*stop)], fill=color, width=width*SCALE)
        else:
            self.d.line(scaled, fill=color, width=width*SCALE, joint="curve")
        self.svg.append(f'<polyline points="{" ".join(f"{x},{y}" for x,y in points)}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"' + (' stroke-dasharray="10 8"' if dashed else '') + '/>')
        if arrow:
            (ax, ay), (bx, by) = points[-2:]
            angle = math.atan2(by-ay, bx-ax)
            head = [(bx, by)] + [(bx-11*math.cos(angle+o), by-11*math.sin(angle+o)) for o in (-0.48, 0.48)]
            self.d.polygon([(x*SCALE, y*SCALE) for x,y in head], fill=color)
            self.svg.append(f'<polygon points="{" ".join(f"{x:.2f},{y:.2f}" for x,y in head)}" fill="{color}"/>')

    def section(self, y, label):
        self.text(40, y, label, size=18, bold=True, color=MUTED)

    def note(self, y, title, text, color=AMBER):
        self.card(40, y, 1600, 100, title, [text], color=color, size=19)

    def save(self):
        self.out.mkdir(parents=True, exist_ok=True)
        self.svg.append("</svg>")
        (self.out / f"{self.name}.svg").write_text("\n".join(self.svg)+"\n", encoding="utf-8")
        self.im.save(self.out / f"{self.name}.png", optimize=True)
        print(f"Rendered {self.name}: {self.width} x {self.height}")
