from kit import *

LAYOUT = json.loads((Path(__file__).parent / "counter.json").read_text())
KIND = {"flop": CPU, "gate": GOOD, "clock": CLK, "hold": HI}
M2, M3 = CPU, BNE  # the two wiring levels


class Part6(PartCard):
    part, title = 6, "From text to silicon"


class Die:
    """The real counter layout, 150 µm square, drawn at a given place and size."""

    def __init__(self, center=ORIGIN, size=6.6):
        self.c, self.k = np.array(center, float), size / LAYOUT["die"]
        self.edge = Square(size, color=INK, stroke_width=2.5).move_to(center)
        self.rows = VGroup(*[Line(self.at(5.76, 15.12 + 3.78 * i), self.at(144, 15.12 + 3.78 * i), color=FAINT, stroke_width=1) for i in range(32)])

    def at(self, x, y):
        return self.c + np.array([(x - 75) * self.k, (y - 75) * self.k, 0])

    def cell(self, c, where="final"):
        x, y = (c["x"], c["y"]) if where == "final" or not c["rough"] else c["rough"]
        r = Rectangle(width=c["w"] * self.k, height=3.78 * self.k, stroke_width=1, color=KIND[c["kind"]], fill_color=KIND[c["kind"]], fill_opacity=0.55)
        return r.move_to(self.at(x + c["w"] / 2, y + 1.89))

    def wires(self, level, clock=None):
        g = VGroup()
        for l, x1, y1, x2, y2, clk in LAYOUT["wires"]:
            if l == level and (clock is None or clk == clock):
                g.add(Line(self.at(x1, y1), self.at(x2, y2), color=CLK if clk else (M2 if level == 2 else M3), stroke_width=2))
        return g

    def vias(self):
        return VGroup(*[Dot(self.at(x, y), 0.02, color=INK) for x, y in LAYOUT["vias"]])


def cells(*kinds):
    return [c for c in LAYOUT["cells"] if c["kind"] in kinds]


class S23(Narrated):
    number, repo = 23, "asic/core/config.yaml, make synth"

    def construct(self):
        a = block("text", 2.4, 1.2, BNE, 34).shift(LEFT * 4.6)
        b = block("synthesis", 2.8, 1.4, HI, 34)
        c = block("gates", 2.4, 1.2, GOOD, 34).shift(RIGHT * 4.6)
        self.play(FadeIn(a), run_time=0.4)
        self.cue("called synthesis")
        self.play(FadeIn(b), GrowArrow(arrow(a.get_right(), b.get_left(), INK)), run_time=0.5)
        self.cue("builds it from a catalogue")
        self.play(FadeIn(c), GrowArrow(arrow(b.get_right(), c.get_left(), INK)), run_time=0.5)
        self.cue("eighty four of them")
        self.clear_all(0.4)
        cat = VGroup(*[box(0.3 + 0.16 * ((i * 7) % 5), 0.55, (GOOD, CPU, HI, MEM)[i % 4], 0.25, r=0.04, stroke=1.5) for i in range(84)])
        rows = VGroup(*[VGroup(*cat[i : i + 14]).arrange(RIGHT, buff=0.12) for i in range(0, 84, 14)]).arrange(DOWN, buff=0.16).shift(UP * 0.3)
        self.play(FadeIn(rows, lag_ratio=0.02), FadeIn(T("84 standard cells", 34).next_to(rows, UP, 0.3)), run_time=1.2)
        self.cue("gates, flip-flops and buffers")
        ex = VGroup(and_gate(0.6), T("gates", 26, GOOD), block("D", 0.6, 0.7, CPU, 22), T("flip-flops", 26, CPU), Triangle(color=HI, fill_color=HI, fill_opacity=0.2).rotate(-PI / 2).scale(0.33), T("buffers", 26, HI)).arrange(RIGHT, buff=0.35).next_to(rows, DOWN, 0.4)
        self.play(FadeIn(ex), run_time=0.6)

        self.cue("Our counter becomes sixty cells")
        self.clear_all(0.4)
        code = VGroup(*[M(x, 22) for x in ("if (!rst_ni) count_o <= '0;", "else if (en_i) count_o <= count_o + 1'b1;")]).arrange(DOWN, buff=0.2, aligned_edge=LEFT).shift(UP * 2.6)
        self.play(FadeIn(code), run_time=0.3)
        fl = VGroup(*[box(0.85, 0.55, CPU, 0.3, r=0.05) for _ in range(16)]).arrange_in_grid(4, 4, buff=0.12).move_to([-3.3, -0.4, 0])
        gt = VGroup(*[(xor_gate if i % 3 == 0 else and_gate)(0.28) for i in range(44)]).arrange_in_grid(4, 11, buff=(0.1, 0.32)).move_to([3.0, -0.4, 0])
        self.play(LaggedStart(*[FadeIn(x, target_position=code) for x in (*fl, *gt)], lag_ratio=0.02), run_time=1.2)
        self.cue("Sixteen are the flip-flops")
        self.play(FadeIn(T("16 flip-flops", 30, CPU).next_to(fl, DOWN, 0.35)), run_time=0.4)
        self.cue("The other forty four")
        self.play(FadeIn(T("44 other cells", 30, GOOD).next_to(gt, DOWN, 0.35)), run_time=0.4)
        self.cue("The processor becomes")
        self.clear_all(0.4)
        rng = np.random.default_rng(1)
        dots = VGroup(*[Square(0.075, stroke_width=0, fill_color=CPU if rng.random() < 0.11 else GOOD, fill_opacity=0.75) for _ in range(1600)]).arrange_in_grid(40, 40, buff=0.035).shift(LEFT * 3.2)
        self.play(FadeIn(dots), run_time=0.8)
        facts = VGroup(T("22,025 cells", 38, GOOD), T("2,418 of them flip-flops", 32, CPU), T("0.33 mm² of cells", 32)).arrange(DOWN, buff=0.4, aligned_edge=LEFT).move_to([3.2, 0, 0])
        self.play(FadeIn(facts[0]), run_time=0.4)
        self.cue("Around two thousand four hundred")
        self.play(FadeIn(facts[1]), run_time=0.4)
        self.cue("a third of a square millimetre")
        self.play(FadeIn(facts[2]), run_time=0.4)
        self.cue("adds up the delays")
        self.clear_all(0.4)
        r = ruler(10).shift(DOWN * 0.8)
        self.play(FadeIn(r), run_time=0.5)
        self.cue("more than eight nanoseconds")
        u, s = bar(r, 0, 11.75, "slowest path", GOOD), bar(r, 11.75, 20, "8.25 ns to spare", DIM)
        self.play(GrowFromEdge(u[0], LEFT), FadeIn(u[1]), run_time=0.8)
        self.play(FadeIn(s), run_time=0.4)
        self.cue("no wires yet")
        self.play(FadeIn(T("without wires: too good to be true", 34, BAD).shift(UP * 1.6)), run_time=0.5)
        self.finish()


class S24(Narrated):
    number, repo = 24, "asic/chip/config.yaml (planned layout, not final)"

    def construct(self):
        k = 10.2 / 4324
        at = lambda x, y: np.array([(x - 2162) * k, (y - 1217) * k - 0.1, 0])

        def rect(x, y, w, h, c, fill=0.25, sw=2):
            return Rectangle(width=w * k, height=h * k, color=c, stroke_width=sw, fill_color=c, fill_opacity=fill).move_to(at(x + w / 2, y + h / 2))

        die = rect(0, 0, 4324, 2434, INK, 0.03, 3)
        self.cue("where the big things go")
        self.play(Create(die), run_time=0.8)
        self.cue("four point three millimetres")
        self.play(FadeIn(T("4.3 mm", 28, DIM).next_to(die, UP, 0.12)), run_time=0.4)
        self.cue("two point four high")
        self.play(FadeIn(T("2.4 mm", 28, DIM).rotate(PI / 2).next_to(die, LEFT, 0.12)), run_time=0.4)
        self.cue("sixteen blocks")
        W, H = 417, 627
        xs = [389.76, 836.64, 1283.52, 1729.92, 2176.32, 2623.2, 3070.08, 3516.48]
        ram = VGroup(*[rect(x, y, W, H, MEM) for y in (390.18, 1417.5) for x in xs])
        self.play(LaggedStart(*[FadeIn(m, shift=UP * 0.3) for m in ram], lag_ratio=0.06), run_time=1.3)
        self.cue("Instructions are on the left")
        left, right = [i for i in range(16) if i % 8 < 4], [i for i in range(16) if i % 8 >= 4]
        self.play(*[ram[i].animate.set_color(HI) for i in left], FadeIn(T("instructions", 26, HI).move_to(at(1268, 1731))), run_time=0.5)
        self.cue("data on the right")
        self.play(FadeIn(T("data", 26).move_to(at(3055, 1731))), run_time=0.5)
        self.cue("Each block's connections")
        pins = VGroup(*[Line(at(x + 12, y), at(x + W - 12, y), color=INK, stroke_width=6) for y in (390.18 + H, 1417.5) for x in xs])
        self.play(FadeIn(pins), run_time=0.5)
        self.cue("a channel four tenths")
        ch = rect(389.76, 1035, 3543, 365, CPU, 0.35)
        cl = T("0.4 mm", 24).move_to(ch).shift(LEFT * 3.4)
        self.play(FadeIn(ch), FadeIn(cl), run_time=0.5)
        self.cue("The whole processor")
        self.play(FadeIn(T("processor and devices", 28).move_to(ch)), run_time=0.5)
        self.cue("a ring of thirty six pads")
        kinds = ["s", "s", "p", "p", "s", "p", "p", "s", "s"]
        pads = VGroup()
        for i, t in enumerate(kinds):
            c, u = (CPU if t == "s" else CLK), 365 + (i + 0.5) * 3594 / 9
            v = 365 + (i + 0.5) * 1704 / 9
            for x, y, w, h in ((u - 75, 30, 150, 250), (u - 75, 2154, 150, 250), (30, v - 60, 250, 120), (4044, v - 60, 250, 120)):
                pads.add(rect(x, y, w, h, c, 0.45, 1.5))
        self.play(LaggedStart(*[FadeIn(p) for p in pads], lag_ratio=0.03), run_time=1.0)
        leg = VGroup(T("20 signals", 28, CPU), T("16 power", 28, CLK)).arrange(RIGHT, buff=1.0).to_edge(DOWN, buff=0.45).shift(RIGHT * 3)
        self.cue("Only twenty of them")
        self.play(FadeIn(leg[0]), run_time=0.4)
        self.cue("The other sixteen")
        self.play(FadeIn(leg[1]), run_time=0.4)
        self.finish()


class S25(Narrated):
    number, repo = 25, "asic/chip/pdn.tcl (planned layout, not final)"

    def construct(self):
        law = VGroup(T("V", 60, HI), T("=", 50, DIM), T("I", 60, CPU), T("×", 50, DIM), T("R", 60, CLK)).arrange(RIGHT, buff=0.3).shift(UP * 2.0)
        self.play(FadeIn(law), run_time=0.5)
        self.cue("one point two volts")
        wire = Rectangle(width=9, height=0.2, stroke_width=0, fill_opacity=1).shift(DOWN * 0.2)
        wire.set_fill([ManimColor(HI), ManimColor(BAD)], opacity=1).set_sheen_direction(RIGHT)
        l = T("1.2 V", 32, HI).next_to(wire, LEFT, 0.2)
        self.play(FadeIn(l), GrowFromEdge(wire, LEFT), run_time=0.8)
        self.cue("some of that voltage is lost")
        rr = T("less", 32, BAD).next_to(wire, RIGHT, 0.2)
        self.play(FadeIn(rr), run_time=0.4)
        g = VGroup(*[and_gate(0.42).rotate(-PI / 2).move_to([x, -1.2, 0]) for x in np.linspace(-4, 4, 6)])
        self.play(FadeIn(g), run_time=0.4)
        self.cue("the gates at the far end")
        self.play(g[4:].animate.set_color(BAD), FadeIn(T("slower", 28, BAD).next_to(g[4:], DOWN, 0.25)), run_time=0.5)

        self.cue("The answer is plenty")
        self.clear_all(0.4)
        names = ["Metal1", "Metal2", "Metal3", "Metal4", "Metal5", "TopMetal1", "TopMetal2"]
        hs = [0.2] * 5 + [0.62, 0.75]
        y, stack = -2.6, VGroup()
        for i, (n, h) in enumerate(zip(names, hs)):
            c = CPU if i < 5 else CLK
            y += h / 2
            wd = 0.22 if i < 5 else 1.5
            xs = np.linspace(-2.8, 2.8, 9) if i < 5 else (-1.8, 1.8)
            stack.add(VGroup(*[Rectangle(width=wd, height=h, stroke_width=1.5, color=c, fill_color=c, fill_opacity=0.6).move_to([x, y, 0]) for x in xs], M(n, 22, c).move_to([-5.4, y, 0], aligned_edge=LEFT)))
            y += h / 2 + 0.26
        self.cue("seven layers")
        self.play(LaggedStart(*[FadeIn(s, shift=UP * 0.1) for s in stack], lag_ratio=0.15), run_time=1.4)
        self.cue("a fifth of a thousandth")
        self.play(FadeIn(T("thin: 0.2 µm", 28, CPU).move_to([5.0, stack[2].get_y(), 0])), run_time=0.4)
        self.cue("roughly ten times wider")
        self.play(FadeIn(T("wide: about 2 µm", 28, CLK).move_to([4.8, (stack[5].get_y() + stack[6].get_y()) / 2, 0])), run_time=0.4)
        self.cue("Power comes in from the pads")
        self.clear_all(0.4)
        chip = box(8.6, 5.2, INK, 0.03, r=0.05)
        pads = VGroup(*[Square(0.34, color=CLK, fill_color=CLK, fill_opacity=0.6).move_to(p) for p in ([-2.4, 2.35, 0], [2.4, 2.35, 0], [-2.4, -2.35, 0], [2.4, -2.35, 0], [-4.05, 0.9, 0], [-4.05, -0.9, 0], [4.05, 0.9, 0], [4.05, -0.9, 0])])
        ring = Rectangle(width=7.0, height=3.7, color=CLK, stroke_width=11)
        self.play(FadeIn(chip, pads), run_time=0.3)
        self.cue("a ring around the core")
        self.play(Create(ring), FadeIn(T("ring", 26, CLK).move_to([5.0, 1.6, 0])), run_time=0.8)
        self.cue("crosses the chip")
        st = VGroup(*[Line([x, 1.8, 0], [x, -1.8, 0], color=CLK, stroke_width=6) for x in np.linspace(-2.8, 2.8, 8)])
        self.play(Create(st, lag_ratio=0.1), FadeIn(T("straps", 26, CLK).move_to([5.1, 0.2, 0])), run_time=0.8)
        self.cue("drops down to the rows")
        rows = VGroup(*[Line([-3.4, y, 0], [3.4, y, 0], color=CPU, stroke_width=2) for y in np.linspace(-0.4, 0.4, 7)])
        self.play(Create(rows, lag_ratio=0.1), FadeIn(T("rows of cells", 26, CPU).move_to([5.4, -0.5, 0])), run_time=0.8)
        self.cue("Over the memories")
        mem = VGroup(*[Rectangle(width=1.4, height=0.95, color=MEM, fill_color=MEM, fill_opacity=0.35).move_to([x, y, 0]) for y in (1.15, -1.15) for x in (-2.4, -0.8, 0.8, 2.4)])
        ex = VGroup(*[Line(m.get_left() + UP * d, m.get_right() + UP * d, color=HI, stroke_width=3) for m in mem for d in (-0.25, 0.0, 0.25)])
        self.play(FadeIn(mem), run_time=0.3)
        self.play(Create(ex), run_time=0.7)
        self.finish()


class S26(Narrated):
    number, repo = 26, "asic/smoke/config.yaml, make gds-smoke"

    def construct(self):
        die = Die([-2.6, 0.15, 0], 6.7)
        first = cells("flop", "gate")
        self.play(Create(die.edge), run_time=0.5)
        self.cue("they line up in rows")
        self.play(Create(die.rows, lag_ratio=0.03), run_time=0.8)
        tag = T("the real counter, 0.15 mm wide", 24, DIM).move_to([4.2, 3.0, 0])
        key = VGroup(*[VGroup(Square(0.22, color=c, fill_color=c, fill_opacity=0.6), T(n, 25, c)).arrange(RIGHT, buff=0.2) for n, c in (("flip-flops", CPU), ("other cells", GOOD))]).arrange(DOWN, buff=0.22, aligned_edge=LEFT).move_to([3.3, 1.8, 0])
        self.play(FadeIn(tag, key), run_time=0.3)
        self.cue("The tool starts roughly")
        rng = np.random.default_rng(4)
        cs = VGroup(*[die.cell(c, "rough") for c in first])
        home = [c.get_center() for c in cs]
        for c in cs:
            c.move_to(die.c + rng.normal(0, 0.35, 3) * [1, 1, 0])
        self.play(FadeIn(cs), run_time=0.4)
        self.cue("connections like springs")
        w = [tuple(rng.choice(len(cs), 2, replace=False)) for _ in range(46)]
        sp = always_redraw(lambda: VGroup(*[Line(cs[a].get_center(), cs[b].get_center(), color=INK, stroke_width=1, stroke_opacity=0.35) for a, b in w]))
        self.add(sp)
        self.play(*[c.animate.move_to(h) for c, h in zip(cs, home)], run_time=2.6, rate_func=smooth)
        sp.clear_updaters()
        self.cue("every cell is moved to an exact place")
        self.play(FadeOut(sp), run_time=0.2)
        self.play(*[Transform(m, die.cell(c)) for m, c in zip(cs, first)], run_time=1.0)
        self.cue("We don't fill the shelves")
        self.play(FadeIn(VGroup(T("the plan for the chip:", 25, DIM), T("about 1/3 full", 34, HI)).arrange(DOWN, buff=0.15).move_to([4.2, -0.6, 0])), run_time=0.5)

        self.cue("Then comes the clock")
        self.clear_all(0.4)
        root = Dot([0, 2.7, 0], 0.14, color=CLK)
        xs = np.linspace(-5.2, 5.2, 16)
        ff = VGroup(*[box(0.42, 0.5, CPU, 0.25, r=0.05) .move_to([x, -1.4, 0]) for x in xs])
        self.play(FadeIn(root, ff), run_time=0.4)
        self.cue("one wire can't drive")
        lone = VGroup(*[Line(root.get_center(), f.get_top(), color=CLK, stroke_width=1.5) for f in ff])
        self.play(Create(lone), run_time=0.5)
        self.play(lone.animate.set_color(BAD), run_time=0.3)
        self.cue("So the tool builds a tree")
        self.play(FadeOut(lone), run_time=0.2)
        tri = lambda p: Triangle(color=CLK, fill_color=CLK, fill_opacity=0.5).rotate(PI).scale(0.24).move_to(p)
        mid = VGroup(tri([0, 1.9, 0]), *[tri([np.mean(xs[i * 4 : i * 4 + 4]), 0.2, 0]) for i in range(4)])
        self.cue("One buffer drives several")
        trunk = VGroup(Line(root.get_center(), mid[0].get_top(), color=CLK, stroke_width=5), *[path(mid[0].get_bottom(), [0, 1.2, 0], [m.get_x(), 1.2, 0], m.get_top(), color=CLK, width=4) for m in mid[1:]])
        self.play(FadeIn(mid), Create(trunk), run_time=0.9)
        self.cue("a small group of flip-flops")
        leaf = VGroup(*[path(mid[1 + i // 4].get_bottom(), [mid[1 + i // 4].get_x(), -0.6, 0], [f.get_x(), -0.6, 0], f.get_top(), color=CLK, width=3) for i, f in enumerate(ff)])
        self.play(Create(leaf), run_time=0.8)
        self.play(ff.animate(rate_func=there_and_back).set_fill(HI, 0.9), run_time=0.7)
        self.cue("Our counter needs five")
        self.play(FadeIn(T("counter: 5 buffers, 16 flip-flops", 29, CLK).move_to([-3.3, -2.5, 0])), run_time=0.4)
        self.cue("The processor needs more")
        self.play(FadeIn(T("processor: over 300", 29, CLK).move_to([3.6, -2.5, 0])), run_time=0.4)

        self.cue("Being too fast")
        self.clear_all(0.4)
        a, b = (VGroup(box(1.6, 1.8, CLK, 0.2), T("flip-flop", 25)).move_to([x, 0.6, 0]) for x in (-3.6, 3.6))
        ln = Line(a.get_right(), b.get_left(), color=CPU, stroke_width=5)
        self.play(FadeIn(a, b, ln), run_time=0.4)
        self.cue("If a value races")
        p = Dot(a.get_right(), 0.15, color=HI)
        self.play(p.animate(rate_func=linear).move_to(b.get_left()), run_time=0.5)
        self.cue("it spoils the picture")
        bad = T("too early: wrong picture", 30, BAD).shift(DOWN * 1.6)
        self.play(b[0].animate.set_color(BAD), FadeIn(bad), FadeOut(p), run_time=0.4)
        self.cue("A slower clock doesn't help")
        self.cue("puts small delays")
        d = VGroup(*[Triangle(color=HI, fill_color=HI, fill_opacity=0.4).rotate(-PI / 2).scale(0.32).move_to([x, 0.6, 0]) for x in (-1.0, 0, 1.0)])
        self.play(FadeIn(d, lag_ratio=0.3), run_time=0.5)
        p = Dot(a.get_right(), 0.15, color=HI)
        self.play(p.animate(rate_func=linear).move_to(b.get_left()), b[0].animate.set_color(GOOD), FadeOut(bad), FadeIn(T("just late enough", 30, GOOD).move_to(bad)), run_time=1.3)
        self.cue("twenty eight of them")
        self.play(FadeIn(T("28 delays in the counter", 30, HI).shift(DOWN * 2.4)), run_time=0.4)
        self.finish()


class S27(Narrated):
    number, repo = 27, "asic/smoke/config.yaml, make gds-smoke"

    def construct(self):
        die = Die([-2.6, 0.15, 0], 6.7)
        cs = VGroup(*[die.cell(c) for c in LAYOUT["cells"]])
        self.play(Create(die.edge), FadeIn(cs), run_time=0.8)
        self.cue("Think of a city")
        self.play(*[FadeOut(m) for m in (die.edge, cs)], FadeIn(T("a city with roads on several levels", 36)), run_time=0.6)
        to = lambda x, y, z: np.array([x + 0.45 * y, 0.42 * y + z, 0])

        def road(z, vertical, c, op=1.0):
            g = VGroup(Polygon(to(-3.6, -2, z), to(3.6, -2, z), to(3.6, 2, z), to(-3.6, 2, z), color=c, stroke_width=1.5, stroke_opacity=0.5, fill_color=c, fill_opacity=0.06))
            for k in range(7):
                g.add(Line(to(-3 + k, -2, z), to(-3 + k, 2, z), color=c, stroke_width=4) if vertical else Line(to(-3.6, -1.65 + k * 0.55, z), to(3.6, -1.65 + k * 0.55, z), color=c, stroke_width=4))
            return g

        lo, up = road(-1.4, True, M2), road(1.4, False, M3)
        self.cue("On one level")
        self.clear_all(0.3)
        self.play(FadeIn(lo), FadeIn(M("Metal2", 26, M2).move_to([5.6, -1.4, 0])), run_time=0.6)
        self.cue("On the next, east to west")
        self.play(FadeIn(up), FadeIn(M("Metal3", 26, M3).move_to([5.6, 1.4, 0])), run_time=0.6)
        self.cue("a tiny vertical connection")
        via = Line(to(1, 0.55, -1.4), to(1, 0.55, 1.4), color=HI, stroke_width=9)
        turn = VGroup(Line(to(1, -2, -1.4), to(1, 0.55, -1.4), color=HI, stroke_width=9), via, Line(to(1, 0.55, 1.4), to(3.6, 0.55, 1.4), color=HI, stroke_width=9))
        self.play(Create(turn), run_time=1.0)
        self.cue("called a via")
        self.play(FadeIn(T("via", 34, HI).next_to(via, LEFT, 0.2)), run_time=0.3)

        self.cue("First comes a rough plan")
        self.clear_all(0.3)
        rng = np.random.default_rng(6)
        n = 12
        tile = 6.7 / n
        dens = np.zeros((n, n))
        for l, x1, y1, x2, y2, _ in LAYOUT["wires"]:
            for t in np.linspace(0, 1, 40):
                i, j = int((x1 + (x2 - x1) * t) / 150 * n), int((y1 + (y2 - y1) * t) / 150 * n)
                dens[min(i, n - 1), min(j, n - 1)] += (abs(x2 - x1) + abs(y2 - y1)) / 40
        dens /= dens.max()
        heat = VGroup(*[Square(tile * 0.95, stroke_width=1, color=FAINT, fill_color=interpolate_color(ManimColor("#1b2a38"), ManimColor(CLK), dens[i, j]), fill_opacity=0.85).move_to(die.at((i + 0.5) * 150 / n, (j + 0.5) * 150 / n)) for i in range(n) for j in range(n)])
        side = lambda s, y, c=INK, z=29: T(s, z, c).move_to([4.2, y, 0])
        self.play(FadeIn(die.edge), FadeIn(heat, lag_ratio=0.005), FadeIn(side("1. the rough plan", 2.6, HI)), run_time=1.0)
        self.cue("no area gets overcrowded")
        self.play(FadeIn(side("orange: many wires", 1.9, CLK, 25)), run_time=0.4)
        self.cue("Then the detailed router")
        self.play(FadeOut(heat), FadeIn(cs.set_opacity(0.18)), FadeIn(side("2. every wire exactly", 0.9, HI)), run_time=0.6)
        w2, w3 = die.wires(2), die.wires(3)
        self.play(LaggedStart(*[Create(w) for w in (*w2, *w3)], lag_ratio=0.004), run_time=max(1.2, self.until("How wide must") - 0.1))
        for i, (p, s) in enumerate((("How wide must", "wide enough?"), ("How far apart", "far enough apart?"), ("How much metal", "enough around a via?"))):
            self.cue(p)
            self.play(FadeIn(side(s, 0.1 - i * 0.6, INK, 26)), run_time=0.3)

        self.cue("It doesn't get it right")
        keep = {id(x) for x in (die.edge, cs, w2, w3)}
        self.play(*[FadeOut(m) for m in self.mobjects if m is not self.tag and isinstance(m, Text)], run_time=0.3)
        tries = VGroup(T("broken rules", 28, DIM), M("17", 90, BAD)).arrange(DOWN, buff=0.3).move_to([4.2, 1.2, 0])
        self.cue("broke seventeen rules")
        spots = [LAYOUT["vias"][i] for i in rng.choice(len(LAYOUT["vias"]), 17, replace=False)]
        marks = VGroup(*[Circle(0.17, color=BAD, stroke_width=4).move_to(die.at(*s)) for s in spots])
        self.play(FadeIn(tries), LaggedStart(*[GrowFromCenter(m) for m in marks], lag_ratio=0.05), run_time=0.8)
        self.cue("tried again: four")
        self.play(Transform(tries[1], M("4", 90, CLK).move_to(tries[1])), FadeOut(marks[4:]), run_time=0.5)
        self.cue("And again: none")
        self.play(Transform(tries[1], M("0", 90, GOOD).move_to(tries[1])), FadeOut(marks[:4]), run_time=0.5)
        self.cue("three millimetres of wire")
        self.play(FadeIn(side("3.1 mm of wire", -0.7, INK, 30)), run_time=0.4)
        self.cue("six hundred and sixteen")
        self.play(FadeIn(die.vias()), FadeIn(side("616 vias", -1.4, INK, 30)), run_time=0.5)

        self.cue("Once, it got stuck")
        self.clear_all(0.4)
        edge = Line([-5, -1.8, 0], [5, -1.8, 0], color=INK, stroke_width=4)
        ck = Rectangle(width=0.4, height=1.6, color=CLK, fill_color=CLK, fill_opacity=0.7).move_to([0, -1.0, 0])
        nb = Rectangle(width=0.4, height=1.6, color=CPU, fill_color=CPU, fill_opacity=0.7).move_to([0.75, -1.0, 0])
        self.cue("right beside the clock's")
        self.play(FadeIn(edge, ck, nb, T("clock", 28, CLK).next_to(ck, DOWN, 0.15)), run_time=0.5)
        self.cue("extra spacing")
        zone = Rectangle(width=2.4, height=2.9, color=CLK, stroke_width=2, fill_color=CLK, fill_opacity=0.15).move_to([0, -0.34, 0])
        self.play(FadeIn(zone), FadeIn(T("must stay empty", 26, CLK).next_to(zone, UP, 0.15)), run_time=0.5)
        self.cue("the router went on trying")
        sp = Arc(0.45, 0, 1.6 * PI, color=BAD, stroke_width=6).move_to([-4, 1, 0])
        self.play(FadeIn(sp), nb.animate.set_color(BAD), run_time=0.2)
        self.play(Rotate(sp, -3 * PI), run_time=max(0.8, self.until("The fix was") - 0.1), rate_func=linear)
        self.cue("move the connections")
        self.play(nb.animate.shift(RIGHT * 1.9).set_color(GOOD), Transform(sp, check(s=0.8).move_to(sp)), run_time=0.8)
        self.finish()


class S28(Narrated):
    number, repo = 28, "docs/decisions.md 20 and 21, rtl/core/mul.sv, rtl/core/core.sv"

    def construct(self):
        r = ruler(10).shift(DOWN * 0.6)
        u, s = bar(r, 0, 11.75, "gates", GOOD), bar(r, 11.75, 20, "to spare?", DIM)
        self.play(FadeIn(r, u, s), run_time=0.6)
        self.cue("A wire has resistance")
        self.clear_all(0.4)
        n, x0, dx = 6, -5.2, 1.5
        lad = VGroup()
        for i in range(n):
            x = x0 + i * dx
            z = [[x, 1.6, 0]] + [[x + 0.25 + 0.1 * k, 1.6 + (0.15 if k % 2 else -0.15), 0] for k in range(1, 7)] + [[x + 1.05, 1.6, 0], [x + dx, 1.6, 0]]
            res = VMobject(color=CLK, stroke_width=4).set_points_as_corners(np.array(z))
            c = x + dx - 0.15
            cap = VGroup(Line([c, 1.6, 0], [c, 0.95, 0]), Line([c - 0.22, 0.95, 0], [c + 0.22, 0.95, 0]), Line([c - 0.22, 0.8, 0], [c + 0.22, 0.8, 0]), Line([c, 0.8, 0], [c, 0.45, 0]), Line([c - 0.18, 0.45, 0], [c + 0.18, 0.45, 0])).set_stroke(CPU, 4)
            lad.add(VGroup(res, cap))
        self.play(Create(VGroup(*[l[0] for l in lad]), lag_ratio=0.1), FadeIn(T("resistance", 27, CLK).move_to([-4.5, 2.3, 0])), run_time=0.8)
        self.cue("and it has capacitance")
        self.play(FadeIn(VGroup(*[l[1] for l in lad])), FadeIn(T("capacitance", 27, CPU).move_to([5.75, 0.45, 0])), run_time=0.6)
        self.cue("that capacitance has to be charged")
        ax = lambda ox: VGroup(Line([ox, -2.7, 0], [ox + 4, -2.7, 0]), Line([ox, -2.7, 0], [ox, -0.9, 0])).set_stroke(DIM, 2)
        step = VMobject(color=HI, stroke_width=5).set_points_as_corners(np.array([[-5.4, -2.7, 0], [-4.8, -2.7, 0], [-4.8, -1.2, 0], [-1.4, -1.2, 0]], float))
        curve = VMobject(color=BAD, stroke_width=5).set_points_smoothly([np.array([1.4 + 4 * t, -2.7 + 1.5 * (0 if t < 0.15 else 1 - np.exp(-(t - 0.15) * 4.2) * (1 + (t - 0.15) * 4)), 0]) for t in np.linspace(0, 1, 24)])
        self.play(FadeIn(ax(-5.4), ax(1.4), T("near end", 25, HI).move_to([-3.4, -3.05, 0]), T("far end", 25, BAD).move_to([3.4, -3.05, 0])), run_time=0.3)
        self.play(Create(step), run_time=0.6)
        self.play(Create(curve, rate_func=linear), run_time=1.6)

        self.cue("A tool now measures this")
        self.clear_all(0.4)
        q = T("the same layout, measured three times", 36).to_edge(UP, buff=0.8)
        self.play(FadeIn(q), run_time=0.4)
        cond = VGroup(*[VGroup(box(3.6, 2.6, c, 0.1), T(a, 34, c), T(b, 34, c), T(d, 28)) for a, b, d, c in (("−40 °C", "1.32 V", "everything fast", CPU), ("25 °C", "1.20 V", "normal", GOOD), ("125 °C", "1.08 V", "everything slow", BAD))]).arrange(RIGHT, buff=0.5)
        for g in cond:
            VGroup(*g[1:]).arrange(DOWN, buff=0.25).move_to(g[0])
        for g, w in zip(cond, ("Once for a cold chip", "Once for normal", "And once for a chip")):
            self.cue(w)
            self.play(FadeIn(g, shift=UP * 0.2), run_time=0.4)
        self.cue("has to work in all three")
        self.play(*[FadeIn(check(s=0.4).next_to(g, DOWN, 0.3)) for g in cond], run_time=0.4)

        self.cue("A trial layout with realistic")
        self.clear_all(0.4)
        r = ruler(7.4).shift(LEFT * 2.6 + DOWN * 1.2)
        self.play(FadeIn(r), run_time=0.4)
        self.cue("eight point six nanoseconds")
        a, b = r.at(0), r.at(20)
        over = r.at(28.6)
        m1 = box(b[0] - a[0], 0.55, CLK, 0.45, r=0.04).move_to([(a[0] + b[0]) / 2, a[1] + 0.65, 0])
        m2 = box(over[0] - b[0], 0.55, BAD, 0.55, r=0.04).move_to([(over[0] + b[0]) / 2, a[1] + 0.65, 0])
        ml = T("multiplier", 26).move_to(m1)
        late = T("8.6 ns too late", 28, BAD).next_to(m2, UP, 0.12)
        self.play(GrowFromEdge(m1, LEFT), FadeIn(ml), run_time=0.8)
        self.play(GrowFromEdge(m2, LEFT), FadeIn(late), run_time=0.6)
        self.cue("four smaller multipliers")
        four = VGroup(*[VGroup(box((over[0] - a[0]) * 0.92, 0.3, CLK, 0.35, r=0.03, stroke=1.5), Rectangle(width=0.9, height=0.3, stroke_width=0, fill_color=BAD, fill_opacity=0.7)) for _ in range(4)])
        for i, f in enumerate(four):
            f[0].move_to([a[0] + f[0].width / 2, a[1] + 1.65 + i * 0.36, 0])
            f[1].move_to(f[0].get_right() + LEFT * 0.45)
        self.play(FadeIn(four), run_time=0.6)
        self.cue("its own travelling carry")
        self.play(FadeIn(T("each ends in a carry", 26, BAD).next_to(four, UP, 0.15)), Indicate(VGroup(*[f[1] for f in four]), color=BAD), run_time=0.7)
        self.cue("What worked was cutting")
        self.clear_all(0.3)
        p1, p2 = block("squeeze the rows\ninto 2", 3.9, 1.7, CLK, 30).move_to([-3.2, 0.4, 0]), block("add the\nlast 2", 3.9, 1.7, GOOD, 30).move_to([3.2, 0.4, 0])
        ff = box(0.22, 2.5, CLK, 0.9, r=0.03, stroke=0).move_to([0, 0.4, 0])
        self.play(FadeIn(p1, p2), GrowArrow(arrow(p1.get_right(), p2.get_left(), INK)), run_time=0.5)
        self.play(GrowFromCenter(ff), FadeIn(T("flip-flops: the cut", 27, CLK).move_to([0, 2.05, 0])), run_time=0.5)
        self.cue("it takes three ticks")
        self.play(FadeIn(T("each part fits in a tick", 32, GOOD).move_to([0, -1.6, 0])), run_time=0.4)

        self.cue("The next problem was addresses")
        self.clear_all(0.4)
        big = [("calculate", CPU), ("check", HI), ("ask memory", MEM)]
        before = VGroup(*[block(n, 2.4, 0.8, c, 27) for n, c in big]).arrange(RIGHT, buff=0.5).move_to([0.6, 1.5, 0])
        bl = T("before", 30, DIM).move_to([-5.2, 1.5, 0])
        self.play(FadeIn(bl), run_time=0.2)
        for i, w in enumerate(("worked out its address", "checked that the address", "only then asked")):
            self.cue(w)
            self.play(FadeIn(before[i]), *([GrowArrow(arrow(before[i - 1].get_right(), before[i].get_left(), INK))] if i else []), run_time=0.4)
        self.cue("Now it has a small adder")
        c, k, q = block("small adder", 2.4, 0.8, CPU, 27), block("check", 2.4, 0.8, HI, 27), block("ask memory", 2.4, 0.8, MEM, 27)
        c.move_to([before[0].get_x(), -1.2, 0])
        q.move_to([before[1].get_x() + 0.3, -0.7, 0])
        k.move_to([before[1].get_x() + 0.3, -1.75, 0])
        self.play(FadeIn(T("after", 30, DIM).move_to([-5.2, -1.2, 0]), c), run_time=0.4)
        self.cue("it asks at once")
        self.play(FadeIn(q, k), GrowArrow(arrow(c.get_right(), q.get_left(), INK)), GrowArrow(arrow(c.get_right(), k.get_left(), INK)), run_time=0.6)
        self.cue("the memory ignores")
        self.play(FadeIn(path(k.get_right(), k.get_right() + RIGHT * 0.6, [k.get_right()[0] + 0.6, q.get_y(), 0], q.get_right(), color=BAD, tip=True), T("bad? ignore it", 26, BAD).move_to([5.3, -1.2, 0])), run_time=0.5)
        self.cue("without costing a single tick")
        self.play(FadeIn(T("0 extra ticks", 30, GOOD).move_to([0.6, -2.7, 0])), run_time=0.4)

        self.cue("This is the loop")
        self.clear_all(0.4)
        pos = [[0, 2.3, 0], [3.4, 0, 0], [0, -2.3, 0], [-3.4, 0, 0]]
        nodes = VGroup(*[block(n, 2.3, 0.85, c, 29).move_to(p) for (n, c), p in zip((("draw it", CPU), ("measure it", CLK), ("change the text", BNE), ("test again", GOOD)), pos)])
        turns = VGroup(*[CurvedArrow(*e, angle=-PI / 4, color=INK, stroke_width=4, tip_length=0.2) for e in (([1.25, 2.2, 0], [3.3, 0.55, 0]), ([3.3, -0.55, 0], [1.25, -2.2, 0]), ([-1.25, -2.2, 0], [-3.3, -0.55, 0]), ([-3.3, 0.55, 0], [-1.25, 2.2, 0]))])
        for i, w in enumerate(("You draw it", "measure it", "change the text", "test everything")):
            self.cue(w)
            self.play(FadeIn(nodes[i]), *([Create(turns[i - 1])] if i else []), run_time=0.4)
        self.play(Create(turns[3]), run_time=0.4)
        self.finish()


class S29(Narrated):
    number, repo = 29, "asic/check_signoff.py, .github/workflows"

    def construct(self):
        die = Die([-3.9, 0.35, 0], 5.0)
        lay = VGroup(die.edge, *[die.cell(c) for c in LAYOUT["cells"]], die.wires(2), die.wires(3))
        qs = VGroup(*[T(q, 33, INK) for q in ("can it be made?", "is it the same circuit?", "will it survive?", "is it fast enough?")]).arrange(DOWN, buff=0.65, aligned_edge=LEFT).move_to([3.0, 0.35, 0])
        self.play(FadeIn(lay), run_time=0.8)
        self.cue("called sign-off")
        head = T("sign-off", 40, HI).to_edge(UP, buff=0.3).set_x(3.0)
        self.play(FadeIn(head), run_time=0.4)
        self.cue("Can it be made")
        self.play(FadeIn(qs[0]), run_time=0.3)
        self.cue("go through every shape")
        scan = Line(die.at(0, 0), die.at(0, 150), color=HI, stroke_width=4)
        self.play(scan.animate.move_to((die.at(150, 0) + die.at(150, 150)) / 2), run_time=1.8, rate_func=linear)
        ck = VGroup(*[check(s=0.36).next_to(q, LEFT, 0.3) for q in qs])
        self.play(FadeOut(scan), FadeIn(ck[0]), run_time=0.3)
        self.cue("Is it still the same circuit")
        self.play(FadeIn(qs[1]), run_time=0.3)
        self.cue("It finds every transistor")
        self.play(FadeOut(lay, qs, ck[0], head), run_time=0.3)

        def net(c, x):
            g = VGroup(xor_gate(0.6).move_to([x - 1, 0.9, 0]), and_gate(0.6).move_to([x - 1, -0.7, 0]), and_gate(0.6).move_to([x + 1.2, 0.1, 0]))
            g.add(path(g[0].get_right(), [x + 0.2, 0.9, 0], [x + 0.2, 0.25, 0], g[2].get_left() + UP * 0.15, color=INK), path(g[1].get_right(), [x + 0.2, -0.7, 0], [x + 0.2, -0.05, 0], g[2].get_left() + DOWN * 0.15, color=INK))
            return VGroup(box(4.6, 3.4, c, 0.05).move_to([x, 0.1, 0]), g)

        L, R = net(MEM, -3.3), net(GOOD, 3.3)
        self.play(FadeIn(L, T("found in the drawing", 27, MEM).next_to(L, UP, 0.15)), run_time=0.5)
        self.cue("compared with the gates")
        self.play(FadeIn(R, T("the gates we started from", 27, GOOD).next_to(R, UP, 0.15)), run_time=0.5)
        self.cue("If one wire went")
        self.play(FadeIn(T("=", 60, GOOD).move_to([0, 0.1, 0])), run_time=0.3)

        self.cue("Will it survive being made")
        self.clear_all(0.4)
        gate = block("transistor", 2.0, 0.9, CPU, 26).move_to([4.6, -1.5, 0])
        w1 = Line([-5.5, 0.4, 0], [4.6, 0.4, 0], color=CLK, stroke_width=9)
        w2 = Line([4.6, 0.4, 0], gate.get_top(), color=CLK, stroke_width=9)
        self.play(FadeIn(w1, w2, gate), run_time=0.4)
        self.cue("collect electric charge")
        ch = VGroup(*[T("+", 34, HI).move_to([x, 1.0 + 0.15 * (i % 2), 0]) for i, x in enumerate(np.linspace(-5.2, 4, 14))])
        self.play(LaggedStart(*[FadeIn(c, shift=DOWN * 0.8) for c in ch], lag_ratio=0.08), run_time=1.2)
        self.cue("break through the delicate")
        self.play(gate[0].animate.set_color(BAD), Flash(gate, color=BAD, flash_radius=1), run_time=0.6)
        self.cue("So long wires are interrupted")
        hop = path([2.4, 0.4, 0], [2.4, 1.7, 0], [3.6, 1.7, 0], [3.6, 0.4, 0], color=MEM, width=9)
        gap = Rectangle(width=0.95, height=0.3, stroke_width=0, fill_color=BG, fill_opacity=1).move_to([3.0, 0.4, 0])
        self.play(FadeOut(ch[9:]), FadeIn(gap), Create(hop), gate[0].animate.set_color(CPU), FadeIn(T("a higher level, added later", 26, MEM).next_to(hop, UP, 0.12)), run_time=0.8)
        self.cue("a safe path for the charge")
        safe = VGroup(arrow([0, 0.3, 0], [0, -1.6, 0], GOOD, 6), T("safe path to ground", 26, GOOD).move_to([0, -1.95, 0]))
        self.play(FadeIn(safe), run_time=0.4)
        self.cue("does the timing hold")
        self.clear_all(0.4)
        r = ruler(8).shift(DOWN * 1.6)
        lanes = VGroup(bar(r, 0, 20 - 14.76, "fast", CPU, 2), bar(r, 0, 20 - 14.26, "typical", GOOD, 1), bar(r, 0, 20 - 13.35, "slow", BAD, 0))
        self.play(FadeIn(r), LaggedStart(*[GrowFromEdge(x, LEFT) for x in lanes], lag_ratio=0.3), FadeIn(T("the counter, with real wires", 29, DIM).to_edge(UP, buff=0.9)), run_time=1.0)

        self.cue("One lesson was built")
        self.clear_all(0.4)
        names = ["Routing DRC", "Magic DRC", "KLayout DRC", "LVS", "Antenna", "Setup violations", "Hold violations"]
        rep = VGroup()
        for i, n in enumerate(names):
            row = VGroup(M("ok", 27, GOOD), M(n, 27), M("0", 27))
            for c, x in zip(row, (-3.6, -2.6, 3.2)):
                c.move_to([x, 2.4 - i * 0.55, 0], aligned_edge=LEFT)
            rep.add(row)
        self.play(LaggedStart(*[FadeIn(x) for x in rep], lag_ratio=0.1), run_time=0.9)
        self.cue("The tools can skip a step")
        miss = VGroup(M("??", 27, BAD).move_to(rep[4][0], aligned_edge=LEFT), M("not run", 27, BAD).move_to(rep[4][2], aligned_edge=LEFT))
        old = VGroup(rep[4][0], rep[4][2])
        self.play(FadeOut(old), FadeIn(miss), run_time=0.4)
        self.cue("treats a missing result")
        res = M("SIGN-OFF FAILED", 36, BAD).move_to([0, -2.1, 0])
        self.play(FadeIn(res), run_time=0.4)
        self.cue("The counter goes through all")
        self.play(FadeOut(miss), FadeIn(old), FadeOut(res), FadeIn(M("SIGN-OFF PASSED", 36, GOOD).move_to(res)), run_time=0.6)
        self.cue("seventy seven steps")
        self.play(FadeIn(T("77 steps", 34, HI).move_to([5.4, 0.6, 0])), run_time=0.4)
        self.cue("every change")
        self.play(FadeIn(T("repeated for every change", 27, DIM).move_to([0, -2.75, 0])), run_time=0.4)
        self.finish()


class S30(Narrated):
    number, repo = 30, "asic/core_layout (a trial run)"

    def layer(self, name):
        return ImageMobject(str(Path(__file__).parent / "core" / f"{name}.png")).scale_to_fit_height(6.7).move_to([-3.1, 0.15, 0])

    def construct(self):
        side = lambda m, y: m.move_to([0.75, y, 0], aligned_edge=LEFT)
        cells_ = self.layer("cells")
        edge = Rectangle(width=cells_.width, height=cells_.height, color=INK, stroke_width=2).move_to(cells_)
        what = VGroup(T("the processor alone", 38), T("no memories, no pads yet", 29, DIM)).arrange(DOWN, buff=0.2, aligned_edge=LEFT)
        self.play(Create(edge), FadeIn(side(what, 0.2)), run_time=0.8)
        self.cue("eight tenths of a millimetre")
        self.play(FadeOut(what), run_time=0.3)
        self.play(FadeIn(side(T("0.8 mm wide", 34), 3.0)), run_time=0.4)
        self.cue("twenty five thousand cells")
        self.play(FadeIn(cells_), FadeIn(side(T("about 25,000 cells", 34, DIM), 2.4)), run_time=1.0)

        parts = VGroup()
        for i, (phrase, name, text, color) in enumerate((
            ("Here are the registers", "registers", "registers", CPU),
            ("the pipeline and its arithmetic", "pipeline", "pipeline, arithmetic", CLK),
            ("handles interruptions", "special", "interruptions, counters", MEM),
            ("multiplication and division", "multiply", "multiply, divide", BNE),
        )):
            self.cue(phrase)
            parts.add(side(VGroup(Square(0.3, color=color, fill_color=color, fill_opacity=0.8), T(text, 31, color)).arrange(RIGHT, buff=0.25), 1.4 - i * 0.62))
            self.play(FadeIn(self.layer(name)), FadeIn(parts[-1]), run_time=0.7)
        self.cue("Nobody told the tool")
        self.play(FadeIn(side(T("nobody chose these regions", 31, HI), -1.5)), run_time=0.5)

        self.cue("The clock reaches all of it")
        self.clear_all(0.4, keep=(edge, cells_))
        self.play(FadeIn(self.layer("clock")), FadeIn(side(T("328 clock buffers", 34, CLK), 2.6)), run_time=1.0)
        self.cue("small delays")
        self.play(FadeIn(self.layer("delays")), FadeIn(side(T("2,075 small delays", 34, HI), 1.9)), run_time=1.0)

        self.cue("Then come the wires")
        self.clear_all(0.4, keep=(edge, cells_))
        self.play(FadeIn(self.layer("wires")), run_time=0.8)
        x0, y0, h = 1.5, -1.2, 3.6
        base_line = Line([x0 - 0.5, y0, 0], [x0 + 4.9, y0, 0], color=DIM, stroke_width=2)
        head = T("broken rules after each try", 28, DIM).move_to([x0 + 2.2, y0 + h + 0.75, 0])
        tries = [13595, 8575, 8348, 138, 0]
        bars = VGroup()
        for i, n in enumerate(tries):
            b = Rectangle(width=0.75, height=max(h * n / tries[0], 0.03), stroke_width=1.5, color=GOOD if n == 0 else BAD, fill_color=GOOD if n == 0 else BAD, fill_opacity=0.6)
            b.move_to([x0 + i * 1.1, y0, 0], aligned_edge=DOWN)
            bars.add(VGroup(b, T(f"{n:,}", 26, GOOD if n == 0 else INK).next_to(b, UP, 0.1), T(str(i + 1), 24, DIM).next_to([x0 + i * 1.1, y0, 0], DOWN, 0.12)))
        self.play(FadeIn(base_line, head), run_time=0.3)
        for phrase, some in (("The first try", bars[:1]), ("The second and third", bars[1:3]), ("The fourth", bars[3:4]), ("the fifth", bars[4:])):
            self.cue(phrase)
            self.play(*[GrowFromEdge(b[0], DOWN) for b in some], *[FadeIn(b[1:]) for b in some], run_time=0.6)
        self.cue("One point three metres")
        nums = level(VGroup(T("1.3 m of wire", 32), T("178,000 vias", 32)).arrange(RIGHT, buff=0.7).move_to([x0 + 2.2, -2.2, 0]))
        self.play(FadeIn(nums[0]), run_time=0.4)
        self.cue("vias")
        self.play(FadeIn(nums[1]), run_time=0.4)

        self.cue("And is it fast enough")
        self.clear_all(0.4)
        r = ruler(9.6).shift(DOWN * 1.4)
        self.play(FadeIn(r), FadeIn(T("the slowest path, with real wires", 32).to_edge(UP, buff=0.8)), run_time=0.6)
        for i, (phrase, spare, name, color) in enumerate((("In a cold chip", 6.82, "cold", CPU), ("In a normal one", 5.85, "normal", GOOD), ("the worst case", 0.56, "hot, low voltage", CLK))):
            self.cue(phrase)
            b = bar(r, 0, 20 - spare, name, color, 2 - i)
            self.play(GrowFromEdge(b[0], LEFT), FadeIn(b[1:]), run_time=0.8)
            if i == 0:
                self.add(T("to spare", 25, DIM).move_to([r.at(20)[0] + 0.85, b[0].get_y() + 0.6, 0]))
            self.play(FadeIn(T(f"{spare:.1f} ns" if spare > 1 else f"{spare} ns", 28, color).move_to([r.at(20)[0] + 0.85, b[0].get_y(), 0])), run_time=0.3)
        self.cue("it's enough")
        self.play(FadeIn(T("in time for every tick", 36, GOOD).to_edge(DOWN, buff=0.75)), run_time=0.5)
        self.finish()
