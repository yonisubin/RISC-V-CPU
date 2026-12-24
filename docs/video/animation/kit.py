"""Look and timing shared by all scenes.

Colours mean the same thing in every scene:
  one / high YELLOW-ish, zero / low grey-blue; the four program lines LW, ADD, ADDI, BNE;
  processor BLUE, memory PURPLE, devices TEAL, clock ORANGE, good GREEN, wrong RED.
"""

import json
import os
import re
from pathlib import Path

import numpy as np
from manim import *

ROOT = Path(__file__).resolve().parents[3]
AUDIO = Path(os.environ.get("NARRATION", ROOT / "build/video/audio"))

BG = "#0e1014"
INK, DIM, FAINT = "#ece8df", "#8b909a", "#343a46"
CPU, MEM, DEV, CLK = "#58c4dd", "#a987d8", "#4fbfa3", "#ff9a3c"
GOOD, BAD = "#83c167", "#fc5f55"
HI, LO = "#f7d547", "#5d7394"
LW, ADD, ADDI, BNE = "#58c4dd", "#83c167", "#f7d547", "#e07acb"
PROGRAM = [
    (LW, "lw   t0, 0(a0)", "load the next number"),
    (ADD, "add  t1, t1, t0", "add it to the total"),
    (ADDI, "addi a0, a0, 4", "move to the next position"),
    (BNE, "bne  a0, a1, loop", "not at the end? go back"),
]
STAGES = ["Fetch", "Decode", "Execute", "Memory", "Write back"]

config.background_color = BG


def big(text, size, **kw):
    drawn = min(96, 3000 / max(len(text), 1))  # very long lines would wrap
    return Text(text, font_size=drawn, **kw).scale(size / drawn)


def T(text, size=30, color=INK, **kw):
    """Serif text. Set large and scaled down, which keeps the letter spacing even."""
    return big(text, size, font="CMU Serif", color=color, **kw)


def M(text, size=24, color=INK, **kw):
    """Code."""
    return big(text, size, font="CMU Typewriter Text", color=color, disable_ligatures=True, **kw)


def base(t):
    """Height of the line that the letters of a T stand on."""
    k = next((i for i, c in enumerate(t.text.replace(" ", "")) if c not in "gjpqyQ,;-"), 0)
    return t[k].get_bottom()[1]


def level(group):
    """Put texts that stand in a row on one line."""
    y = base(group[0])
    for t in group[1:]:
        t.shift(UP * (y - base(t)))
    return group


def box(w, h, color=CPU, fill=0.14, r=0.12, stroke=2.5):
    return RoundedRectangle(width=w, height=h, corner_radius=min(r, h / 3, w / 3), color=color,
                            stroke_width=stroke, fill_color=color, fill_opacity=fill)


def block(label, w=2.2, h=1.0, color=CPU, size=26, fill=0.14, mono=False, ink=INK):
    """A labelled box. [0] is the box, [1] the label."""
    b = box(w, h, color, fill)
    t = (M if mono else T)(label, size, ink)
    if t.width > w * 0.88:
        t.scale(w * 0.88 / t.width)
    t.move_to(b)
    if not mono and "\n" not in label:  # same baseline in every box of the same size
        t.shift(UP * (b.get_y() - 0.0038 * size * min(1, w * 0.88 / max(t.width, 0.01) + 1) - base(t)))
    return VGroup(b, t)


def arrow(a, b, color=DIM, width=3.5, buff=0.08, **kw):
    return Arrow(a, b, color=color, stroke_width=width, buff=buff, tip_length=0.17,
                 max_tip_length_to_length_ratio=0.4, max_stroke_width_to_length_ratio=20, **kw)


def path(*points, color=DIM, width=3.5, tip=False):
    points = [np.array(p, float) for p in points]
    line = VMobject(color=color, stroke_width=width)
    if tip:  # drawn apart: add_tip would tilt a line with corners
        d = normalize(points[-1] - points[-2])
        head = Polygon(points[-1], points[-1] - 0.2 * d + 0.1 * rotate_vector(d, PI / 2), points[-1] - 0.2 * d - 0.1 * rotate_vector(d, PI / 2),
                       color=color, fill_color=color, fill_opacity=1, stroke_width=0)
        points[-1] = points[-1] - 0.15 * d
        line.add(head)
    return line.set_points_as_corners(points)


def check(color=GOOD, s=0.3):
    return VMobject(color=color, stroke_width=6).set_points_as_corners(
        [LEFT * s * 0.5, DOWN * s * 0.42, RIGHT * s * 0.75 + UP * s * 0.6])


def cross(color=BAD, s=0.3):
    return VGroup(Line(UL * s / 2, DR * s / 2), Line(UR * s / 2, DL * s / 2)).set_stroke(color, 6)


def bits(text, size=30, gap=0.24):
    return VGroup(*[M(c, size, HI if c == "1" else LO) for c in text]).arrange(RIGHT, buff=gap * size / 60)


def program(size=26, words=True, gap=0.34):
    """The running example. rows[i] = (code, words)."""
    rows = VGroup()
    for i, (color, code, meaning) in enumerate(PROGRAM):
        op, rest = code.split(None, 1)
        a, b = M(op, size, color), M(rest, size, color)
        rows.add(VGroup(a, b, T(meaning, size, DIM)) if words else VGroup(a, b))
    for i, row in enumerate(rows):
        y = DOWN * i * (size / 48 + gap)
        for part, x in zip(row, (0, size * 0.044, size * 0.185)):
            part.move_to(y + RIGHT * x, aligned_edge=LEFT)
    return rows.center()


def clock_wave(cycles=6, w=1.6, h=0.5, color=CLK):
    pts = []
    for i in range(cycles):
        x = i * w
        pts += [[x, 0, 0], [x, h, 0], [x + w / 2, h, 0], [x + w / 2, 0, 0]]
    pts.append([cycles * w, 0, 0])
    return VMobject(color=color, stroke_width=4).set_points_as_corners(np.array(pts)).center()


def ruler(width=9.0, label="20 ns"):
    """One clock step. Use point(ns) to place things on it."""
    base = Line(LEFT * width / 2, RIGHT * width / 2, color=CLK, stroke_width=5)
    ticks = VGroup(*[
        Line(DOWN * 0.13, UP * 0.13, color=CLK, stroke_width=5 if i % 10 == 0 else 2)
        .scale(1.9 if i % 10 == 0 else 1).move_to(base.point_from_proportion(i / 20))
        for i in range(21)])
    marks = VGroup(*[T(f"{n}", 22, CLK).next_to(ticks[n], DOWN, 0.12) for n in (0, 10, 20)])
    title = T(f"one tick = {label}", 24, CLK).next_to(marks[1], DOWN, 0.12)
    g = VGroup(base, ticks, marks, title)
    g.at = lambda ns: base.get_start() + (base.get_end() - base.get_start()) * ns / 20
    return g


def bar(rul, start, end, label, color, lane=0, h=0.5, size=24):
    a, b = rul.at(start), rul.at(end)
    r = box(b[0] - a[0], h, color, 0.45, r=0.06).move_to([(a[0] + b[0]) / 2, a[1] + 0.62 + lane * 0.68, 0])
    t = T(label, size)
    if t.width > r.width * 0.92:
        t.next_to(r, UP, 0.1)
    else:
        t.move_to(r)
    return VGroup(r, t)


def pipeline(w=2.15, h=1.35, gap=0.42, names=STAGES):
    """Five stages with flip-flops between them: g.stages, g.flops."""
    stages = VGroup(*[VGroup(box(w, h, CPU, 0.08), T(n, 25)) for n in names]).arrange(RIGHT, buff=gap)
    for s in stages:
        s[1].next_to(s[0], UP, 0.14).shift(UP * (s[0].get_top()[1] + 0.14 - s[1][0].get_bottom()[1]))  # common baseline
    flops = VGroup(*[box(0.13, h * 1.12, CLK, 0.85, r=0.04, stroke=0)
                     .move_to((stages[i][0].get_right() + stages[i + 1][0].get_left()) / 2) for i in range(len(names) - 1)])
    g = VGroup(stages, flops)
    g.stages, g.flops = stages, flops
    return g


def token(i, w=1.5, h=0.62, size=24):
    """A program line travelling through the pipeline."""
    color, code, _ = PROGRAM[i]
    return VGroup(box(w, h, color, 0.35), M(code.split()[0], size, INK))


def and_gate(s=1.0, color=GOOD, nand=False):
    body = VMobject(color=color, stroke_width=4, fill_color=color, fill_opacity=0.15)
    body.start_new_path(np.array([-0.6, -0.5, 0]))
    body.add_line_to(np.array([0, -0.5, 0]))
    arc = Arc(radius=0.5, start_angle=-PI / 2, angle=PI)
    body.append_points(arc.points)
    body.add_line_to(np.array([-0.6, 0.5, 0]))
    body.add_line_to(np.array([-0.6, -0.5, 0]))
    legs = VGroup(Line([-1, 0.25, 0], [-0.6, 0.25, 0]), Line([-1, -0.25, 0], [-0.6, -0.25, 0]), Line([0.5, 0, 0], [1, 0, 0])).set_stroke(INK, 3)
    return VGroup(legs, body).scale(s)


def xor_gate(s=1.0, color=CPU):
    body = VMobject(color=color, stroke_width=4, fill_color=color, fill_opacity=0.15)
    a, b, c = np.array([-0.55, 0.5, 0]), np.array([0.6, 0, 0]), np.array([-0.55, -0.5, 0])
    body.append_points(ArcBetweenPoints(b, a, angle=PI / 4).points)
    body.append_points(ArcBetweenPoints(a, c, angle=-PI / 3).points)
    body.append_points(ArcBetweenPoints(c, b, angle=PI / 4).points)
    extra = ArcBetweenPoints(a, c, angle=-PI / 3).shift(LEFT * 0.16).set_stroke(color, 4)
    legs = VGroup(Line([-1, 0.25, 0], [-0.5, 0.25, 0]), Line([-1, -0.25, 0], [-0.5, -0.25, 0]), Line([0.6, 0, 0], [1, 0, 0])).set_stroke(INK, 3)
    return VGroup(legs, extra, body).scale(s)


def registers(cols=4, rows=8, w=0.62, h=0.36, color=CPU):
    return VGroup(*[box(w, h, color, 0.12, r=0.05, stroke=1.5) for _ in range(cols * rows)]).arrange_in_grid(rows, cols, buff=0.07)


def source(file, start, count, size=15, width=88):
    """Real lines of the project, lightly coloured."""
    lines = (ROOT / file).read_text().splitlines()[start - 1 : start - 1 + count]
    out = VGroup()
    for i, line in enumerate(lines):
        if not line.strip() or "-----" in line:  # blank and banner lines
            continue
        color = DIM if line.strip().startswith("//") else INK
        indent = len(line) - len(line.lstrip())
        line = line[:width].strip()
        t = M(line, size, color)
        if color == INK:
            for word, c in (("assign", BNE), ("always_ff", BNE), ("logic", CPU), ("if", ADDI), ("else", ADDI), ("begin", DIM), ("end", DIM)):
                for m in re.finditer(rf"\b{word}\b", line):
                    t[m.start() : m.end()].set_color(c)
        t.move_to([indent * size * 0.0086, -i * size * 0.0215, 0], aligned_edge=LEFT)
        out.add(t)
    return out


def fade_line(line, opacity):
    """Animation that dims a line without filling its shape."""
    return AnimationGroup(line.animate.set_stroke(opacity=opacity), *[h.animate.set_fill(opacity=opacity) for h in line.submobjects])


def flat(text):
    return re.sub(r"[^a-z0-9 ]", "", text.lower().replace("-", " "))


def estimate(number):
    """Rough timing, to try a scene before its narration is recorded."""
    from narrate import GAP, LEAD, PARAGRAPH, narration

    marks, t = [], LEAD
    for paragraph in narration()[number][1]:
        for sentence in paragraph:
            length = 0.063 * len(sentence)
            marks.append({"text": sentence, "start": t, "end": t + length})
            t += length + GAP
        t += PARAGRAPH - GAP
    return {"length": t + 1.4, "sentences": marks}


class Narrated(Scene):
    """A scene whose animations wait for words of its narration."""

    number = 0
    repo = None  # where the thing on screen lives in the project

    def setup(self):
        self.from_ = 0
        if not self.number:
            return
        recorded = AUDIO / f"scene{self.number:02d}.json"
        info = json.loads(recorded.read_text()) if recorded.exists() else estimate(self.number)
        self.length = info["length"]
        self.text, self.times = "", []
        for s in info["sentences"]:
            words = flat(s["text"]) + " "
            n = max(len(words) - 1, 1)
            self.times += [s["start"] + (s["end"] - s["start"]) * i / n for i in range(len(words))]
            self.text += words
        if recorded.exists():
            self.add_sound(str(AUDIO / f"scene{self.number:02d}.wav"))
        if self.repo:
            tag = VGroup(T("in the project:", 17, DIM), M(self.repo, 15, DIM)).arrange(RIGHT, buff=0.14)
            self.tag = tag.to_corner(DL, buff=0.22)
            self.add(self.tag)

    @property
    def now(self):
        return self.renderer.time

    def when(self, phrase):
        i = self.text.find(flat(phrase), self.from_)
        if i < 0:
            raise ValueError(f"scene {self.number}: {phrase!r} is not in the narration after {self.text[max(0, self.from_ - 40):self.from_]!r}")
        return i, self.times[i]

    def cue(self, phrase, early=0.15):
        """Hold the picture until these words are spoken."""
        i, t = self.when(phrase)
        self.from_ = i + 1
        gap = t - early - self.now
        if gap > 1 / config.frame_rate:
            self.wait(gap, frozen_frame=not self.moving)
        elif gap < -0.4:
            print(f"LATE scene {self.number} {-gap:.1f} s at {phrase!r}", flush=True)

    moving = False  # set while updaters should keep running during waits

    def until(self, phrase, floor=0.3):
        """Seconds left before these words."""
        return max(floor, self.when(phrase)[1] - 0.15 - self.now)

    def clear_all(self, run_time=0.6, keep=()):
        kept = {id(m) for k in (*keep, getattr(self, "tag", None)) if k is not None for m in k.get_family()}
        gone = [m for m in self.mobjects if id(m) not in kept]
        if gone:
            self.play(*[FadeOut(m) for m in gone], run_time=run_time)

    def finish(self):
        """Hold until the narration has ended, then fade to the background."""
        self.moving = False
        rest = self.length - 0.6 - self.now
        if rest > 0.05:
            self.wait(rest)
        elif rest < -0.4:
            print(f"LATE scene {self.number} {-rest:.1f} s at the end", flush=True)
        self.play(*[FadeOut(m) for m in self.mobjects], run_time=0.6)


PARTS = ["basics", "plan", "architecture", "RTL", "testing", "layout", "your turn"]


def journey(current=None, width=12.0):
    dots = VGroup(*[Dot(radius=0.13, color=FAINT) for _ in PARTS]).arrange(RIGHT, buff=(width - 7 * 0.26) / 6)
    line = Line(dots[0].get_center(), dots[-1].get_center(), color=FAINT, stroke_width=4)
    names = VGroup(*[T(p, 24, DIM).next_to(d, DOWN, 0.22) for p, d in zip(PARTS, dots)])
    if current is not None:
        for i in range(current + 1):
            dots[i].set_color(CPU if i < current else HI)
        dots[current].scale(1.5)
        names[current].set_color(HI)
    return VGroup(line, dots, names)


class PartCard(Scene):
    part, title = 0, ""

    def construct(self):
        head = T(f"Part {self.part}", 30, HI)
        name = T(self.title, 58)
        VGroup(head, name).arrange(DOWN, buff=0.3).shift(UP * 0.7)
        j = journey(self.part - 1).shift(DOWN * 1.9)
        self.play(FadeIn(head, shift=UP * 0.2), Write(name), Create(j[0]), FadeIn(j[1:], lag_ratio=0.1), run_time=1.3)
        self.wait(1.5)
        self.play(FadeOut(VGroup(head, name, j)), run_time=0.5)
