from kit import *


class Part1(PartCard):
    part, title = 1, "The basics"


class S01(Narrated):
    number, repo = 1, "rtl/core/core.sv"

    def construct(self):
        code = source("rtl/core/core.sv", 190, 44, 17).move_to(ORIGIN).align_to([0, 3.7, 0], UP)
        self.play(FadeIn(code, run_time=1.0))
        self.play(code.animate.shift(UP * 3), run_time=self.until("It's small"), rate_func=linear)
        chip = block("processor", 3.4, 3.4, CPU, 38)
        pins = VGroup()
        for side, turn in ((LEFT, 0), (RIGHT, 0), (UP, 1), (DOWN, 1)):
            for k in range(-3, 4):
                p = Rectangle(width=0.3, height=0.13, stroke_width=0, fill_color=DIM, fill_opacity=1)
                if turn:
                    p.rotate(PI / 2)
                pins.add(p.move_to(side * 1.88 + (RIGHT if turn else UP) * k * 0.44))
        self.play(FadeOut(code, scale=0.15), FadeIn(chip, scale=1.6), run_time=0.9)
        self.play(LaggedStart(*[GrowFromCenter(p) for p in pins], lag_ratio=0.02), run_time=0.4)
        whole = VGroup(chip, pins)

        self.cue("thirty two bits at a time")
        word = bits("01101001110010100011010111010010", 24).next_to(whole, UP, 0.45)
        n32 = T("32 bits at a time", 28, DIM).next_to(word, UP, 0.2)
        self.play(FadeIn(word, lag_ratio=0.03), FadeIn(n32), run_time=1.0)
        self.cue("fifty million")
        wave = clock_wave(9, 1.1, 0.42).next_to(whole, DOWN, 0.4)
        rate = T("50,000,000 steps per second", 30, CLK).next_to(wave, DOWN, 0.25)
        self.play(Create(wave), FadeIn(rate), run_time=1.4)
        self.cue("a complete, working design")
        self.play(FadeOut(VGroup(word, n32, wave, rate)), run_time=0.5)
        ideas = [("programs written in C", CPU, "printf(\"hello\")"), ("the outside world", DEV, "text, lights, buttons"), ("a real silicon chip", MEM, "being prepared")]
        cards = VGroup(*[VGroup(T(a, 27, c), (M if i == 0 else T)(b, 20 if i == 0 else 23, DIM)).arrange(DOWN, buff=0.12) for i, (a, c, b) in enumerate(ideas)])
        cards[0].move_to(LEFT * 4.7)
        cards[1].move_to(RIGHT * 4.6)
        cards[2].next_to(whole, DOWN, 0.4)
        wires = [arrow(cards[0].get_right(), whole.get_left(), CPU), DoubleArrow(whole.get_right(), cards[1].get_left(), color=DEV, stroke_width=3.5, buff=0.08, tip_length=0.17)]
        self.cue("It runs programs written in C")
        self.play(FadeIn(cards[0]), GrowArrow(wires[0]), run_time=0.7)
        self.cue("talk to the outside")
        self.play(FadeIn(cards[1]), GrowArrow(wires[1]), run_time=0.7)
        self.cue("being prepared for")
        self.play(FadeIn(cards[2], shift=UP * 0.2), run_time=0.7)

        self.cue("No chip has been made yet")
        self.play(FadeOut(VGroup(*cards, *wires)), whole.animate.scale(0.8).shift(LEFT * 3.6), run_time=0.8)
        rows = VGroup(*[VGroup(mark, T(t, 32)).arrange(RIGHT, buff=0.35) for mark, t in (
            (cross(DIM), "manufactured chip"), (check(), "precise description: about 2,000 lines"), (check(), "simulation that behaves like the chip"))])
        rows.arrange(DOWN, buff=0.6, aligned_edge=LEFT).next_to(whole, RIGHT, 0.8)
        rows[0][1].set_color(DIM)
        self.play(FadeIn(rows[0]), chip[0].animate.set_fill(opacity=0.03), run_time=0.7)
        self.cue("a precise description")
        self.play(FadeIn(rows[1], shift=LEFT * 0.2))
        self.cue("as a simulation")
        self.play(FadeIn(rows[2], shift=LEFT * 0.2))

        self.cue("We'll go through all of it")
        self.clear_all()
        j = journey()
        self.play(Create(j[0]), LaggedStart(*[GrowFromCenter(d) for d in j[1]], lag_ratio=0.1), run_time=1.1)
        self.play(LaggedStart(*[FadeIn(n) for n in j[2]], lag_ratio=0.1), run_time=0.7)
        for phrase, idx in (("what the parts are", (0, 1, 2)), ("how the design is written", (3,)), ("how it's tested", (4,)), ("the text becomes", (5,))):
            self.cue(phrase)
            self.play(*[AnimationGroup(j[1][i].animate.set_color(HI).scale(1.4), j[2][i].animate.set_color(HI)) for i in idx], run_time=0.6)
        self.cue("what went wrong")
        loops = VGroup(*[CurvedArrow(j[1][a].get_top() + UP * 0.08, j[1][b].get_top() + UP * 0.08, angle=PI / 2.4, color=BAD, stroke_width=3.5, tip_length=0.17) for a, b in ((5, 3), (4, 2))])
        note = T("what went wrong, and what it changed", 28, BAD).next_to(loops, UP, 0.25)
        self.play(*[Create(l) for l in loops], FadeIn(note), run_time=1.2)
        self.finish()


def switch(closed, inverted=False, color=None):
    """A transistor as a switch between (0,.6) and (0,-.6), control on the left."""
    c = color or (HI if closed else LO)
    lever = Line([0, -0.26, 0], [0, 0.26, 0] if closed else [0.27, 0.2, 0], color=c, stroke_width=6)
    g = VGroup(Line([0, 0.6, 0], [0, 0.26, 0]), Line([0, -0.26, 0], [0, -0.6, 0])).set_stroke(c, 4)
    dots = VGroup(Dot([0, 0.26, 0], 0.055), Dot([0, -0.26, 0], 0.055)).set_color(c)
    plate = Line([-0.3, -0.24, 0], [-0.3, 0.24, 0], color=INK, stroke_width=4)
    lead = Line([-0.7, 0, 0], [-0.3, 0, 0], color=INK, stroke_width=3)
    if inverted:
        lead = VGroup(Line([-0.7, 0, 0], [-0.44, 0, 0], color=INK, stroke_width=3), Circle(0.065, color=INK, stroke_width=3).move_to([-0.37, 0, 0]))
    return VGroup(g, lever, dots, plate, lead)


def nand(a, b):
    out = int(not (a and b))
    up, down = [not a, not b], [a, b]
    live = lambda on: HI if on else FAINT
    p = VGroup(*[switch(on, True).move_to([x, 1.45, 0], aligned_edge=RIGHT) for on, x in zip(up, (-0.75, 1.25))])
    n = VGroup(*[switch(on).move_to([y, z, 0], aligned_edge=RIGHT) for on, y, z in zip(down, (0.52, 0.52), (-0.75, -1.95))])
    xs = [s[0][0].get_x() for s in (*p, *n)]
    rail = Line([-2, 2.3, 0], [2, 2.3, 0], color=HI, stroke_width=5)
    wires = VGroup(
        *[Line([x, 2.3, 0], [x, 2.05, 0], color=live(on)) for x, on in zip(xs[:2], up)],
        *[path([x, 0.85, 0], [x, 0.4, 0], [xs[2], 0.4, 0], color=live(on)) for x, on in zip(xs[:2], up)],
        Line([xs[2], 0.4, 0], [xs[2], -0.15, 0], color=live(out) if out else LO),
        Line([xs[2], 0.4, 0], [2.5, 0.4, 0], color=HI if out else LO))
    ground = VGroup(*[Line([-w, -2.62 - 0.12 * i, 0], [w, -2.62 - 0.12 * i, 0], color=LO, stroke_width=4) for i, w in enumerate((0.4, 0.26, 0.12))]).shift(RIGHT * xs[2])
    names = VGroup(*[VGroup(T(t, 26, INK), M(str(v), 26, HI if v else LO)).arrange(RIGHT, buff=0.12).next_to(s, LEFT, 0.12)
                     for t, v, s in (("A", a, p[0]), ("B", b, p[1]), ("A", a, n[0]), ("B", b, n[1]))])
    result = VGroup(T("out", 26), M(str(out), 40, HI if out else LO)).arrange(RIGHT, buff=0.15).next_to([2.5, 0.4, 0], RIGHT, 0.15)
    volt = T("1.2 V", 24, HI).next_to(rail, LEFT, 0.15)
    return VGroup(rail, volt, wires, p, n, ground, names, result)


class S02(Narrated):
    number, repo = 2, "rtl/core/alu.sv"

    def construct(self):
        big = 2.1
        off, on = switch(False).scale(big), switch(True).scale(big)
        off.shift(-off[0].get_center())
        on.shift(-on[0].get_center())
        title = T("transistor", 40).to_edge(UP, buff=0.7)
        ctrl = T("control", 28, DIM).next_to(off, LEFT, 0.3)
        ends = VGroup(T("current in", 28, DIM).next_to(off, UP, 0.15), T("current out", 28, DIM).next_to(off, DOWN, 0.15))
        self.play(FadeIn(title), Create(off), run_time=1.2)
        self.cue("a switch with no moving parts")
        self.play(FadeIn(ends))
        self.cue("A voltage on one terminal")
        level = M("0", 44, LO).next_to(ctrl, DOWN, 0.2)
        self.play(FadeIn(ctrl), FadeIn(level))
        self.cue("current can flow")
        self.play(Transform(off, on), Transform(level, M("1", 44, HI).move_to(level)), run_time=0.5)
        flow = VGroup(*[Dot([0, 1.25, 0], 0.09, color=HI) for _ in range(5)])
        self.play(LaggedStart(*[d.animate(rate_func=linear).shift(DOWN * 2.5) for d in flow], lag_ratio=0.22), run_time=1.6)
        self.play(FadeOut(flow), run_time=0.2)

        self.cue("We only use two voltages")
        self.clear_all(0.5)
        axis = VGroup(Line([-4, -1.2, 0], [4, -1.2, 0], color=LO, stroke_width=2), Line([-4, 1.2, 0], [4, 1.2, 0], color=HI, stroke_width=2)).set_opacity(0.5)
        sig = VMobject(color=INK, stroke_width=5).set_points_as_corners([np.array(p) for p in ([-4, -1.2, 0], [-2.4, -1.2, 0], [-2.4, 1.2, 0], [-0.4, 1.2, 0], [-0.4, -1.2, 0], [1.4, -1.2, 0], [1.4, 1.2, 0], [4, 1.2, 0])])
        v = VGroup(T("1.2 V", 28, HI).next_to(axis[1], LEFT), T("0 V", 28, LO).next_to(axis[0], LEFT))
        self.play(FadeIn(axis, v), Create(sig), run_time=1.0)
        self.cue("High means one")
        one = M("1", 54, HI).next_to(axis[1], RIGHT, 0.4)
        self.play(FadeIn(one, scale=1.5), run_time=0.4)
        self.cue("low means zero")
        zero = M("0", 54, LO).next_to(axis[0], RIGHT, 0.4)
        self.play(FadeIn(zero, scale=1.5), run_time=0.4)
        self.cue("One of those is a bit")
        self.play(FadeIn(T("one bit", 34).next_to(VGroup(one, zero), RIGHT, 0.4)), run_time=0.5)

        self.cue("Connect a few transistors")
        self.clear_all(0.5)
        g = nand(0, 0).shift(LEFT * 2.6)
        self.play(FadeIn(g), run_time=1.0)
        self.cue("a real one from this project")
        name = VGroup(T("NAND", 44), M("sg13g2_nand2_1", 20, DIM)).arrange(DOWN, buff=0.15).move_to([4.2, 2.6, 0])
        self.play(FadeIn(name))
        self.cue("Two of them connect the output to ground")
        ring = SurroundingRectangle(VGroup(g[4], g[6][2:]), color=LO, buff=0.15, corner_radius=0.1)
        self.play(Create(ring))
        table = VGroup(*[VGroup(M(str(a), 32, HI if a else LO), M(str(b), 32, HI if b else LO), T("→", 30, DIM), M(str(int(not (a and b))), 32, LO if a and b else HI)).arrange(RIGHT, buff=0.45) for a, b in ((0, 0), (0, 1), (1, 0), (1, 1))])
        table.arrange(DOWN, buff=0.32).move_to([4.2, -0.5, 0])
        self.cue("The other two")
        self.play(Transform(ring, SurroundingRectangle(VGroup(g[3], g[6][:2]), color=HI, buff=0.15, corner_radius=0.1)))
        self.cue("in every other case")
        self.play(FadeOut(ring), FadeIn(table[0]), run_time=0.4)
        for i, (a, b) in enumerate(((0, 1), (1, 0)), 1):
            self.play(Transform(g, nand(a, b).shift(LEFT * 2.6)), FadeIn(table[i]), run_time=0.6)
        self.cue("the output is low only")
        self.play(Transform(g, nand(1, 1).shift(LEFT * 2.6)), FadeIn(table[3]), run_time=0.8)
        self.play(Create(SurroundingRectangle(table[3], color=INK, buff=0.12, corner_radius=0.08)), run_time=0.5)

        self.cue("Other gates work")
        self.clear_all(0.5)
        ag, xg = and_gate(1.5).move_to([-3.2, 1.3, 0]), xor_gate(1.5).move_to([3.2, 1.3, 0])
        heads = VGroup(T("AND", 38, GOOD).next_to(ag, UP, 0.35), T("exclusive-OR", 38, CPU).next_to(xg, UP, 0.35))

        def truth(fn, x):
            return VGroup(*[VGroup(bits(f"{a}{b}", 32, 0.8), T("→", 28, DIM), bits(str(fn(a, b)), 32)).arrange(RIGHT, buff=0.35) for a, b in ((0, 0), (0, 1), (1, 0), (1, 1))]).arrange(DOWN, buff=0.22).move_to([x, -1.4, 0])

        at, xt = truth(lambda a, b: a & b, -3.2), truth(lambda a, b: a ^ b, 3.2)
        self.cue("AND gives a one")
        self.play(Create(ag), FadeIn(heads[0], at), run_time=0.9)
        self.cue("Exclusive-OR gives")
        self.play(Create(xg), FadeIn(heads[1], xt), run_time=0.9)

        self.cue("Now add two bits")
        self.play(FadeOut(at, xt), VGroup(ag, heads[0]).animate.move_to([4.6, -1.4, 0]).scale(0.8), VGroup(xg, heads[1]).animate.move_to([4.6, 1.7, 0]).scale(0.8), run_time=0.8)
        sums = VGroup()
        for a, b in ((0, 0), (0, 1), (1, 0), (1, 1)):
            sums.add(VGroup(M(str(a), 44, HI if a else LO), T("+", 40, DIM), M(str(b), 44, HI if b else LO), T("=", 40, DIM), M(str(a & b), 44, HI if a & b else LO), M(str(a ^ b), 44, HI if a ^ b else LO)).arrange(RIGHT, buff=0.3))
        sums.arrange(DOWN, buff=0.45).move_to([-2.6, 0, 0])
        self.play(FadeIn(sums[0]), run_time=0.4)
        self.cue("One plus zero is one")
        self.play(FadeIn(sums[1], sums[2]), run_time=0.5)
        self.cue("One plus one is two")
        self.play(FadeIn(sums[3]), run_time=0.5)
        self.cue("carry one")
        self.play(Indicate(sums[3][4], color=HI, scale_factor=1.6))
        self.cue("The digit you write down")
        right = SurroundingRectangle(VGroup(*[s[5] for s in sums]), color=CPU, buff=0.12, corner_radius=0.1)
        self.play(Create(right), Create(arrow(right.get_right() + UP * 0.9, xg.get_left(), CPU)), Indicate(xg[2], color=CPU))
        self.cue("The carry is exactly")
        left = SurroundingRectangle(VGroup(*[s[4] for s in sums]), color=GOOD, buff=0.12, corner_radius=0.1)
        self.play(Create(left), Create(path(left.get_bottom(), [left.get_x(), -3.0, 0], [2.6, -3.0, 0], [2.6, ag[0][1].get_y(), 0], ag[0][1].get_start(), color=GOOD, tip=True)), Indicate(ag[1], color=GOOD))

        self.cue("Chain thirty two of these")
        self.clear_all(0.5)
        cells = VGroup(*[box(0.33, 0.8, CPU, 0.15, r=0.05, stroke=2) for _ in range(32)]).arrange(RIGHT, buff=0.075)
        A, B = "00000000000000000000001111101011", "00000000000000000000000000010101"
        total = f"{int(A, 2) + int(B, 2):032b}"
        rowa, rowb = (VGroup(*[M(c, 22, HI if c == "1" else LO).next_to(cells[i], UP, 0.2 + 0.4 * k) for i, c in enumerate(s)]) for k, s in ((1, A), (0, B)))
        self.play(LaggedStart(*[FadeIn(c, shift=UP * 0.2) for c in reversed(cells)], lag_ratio=0.03), run_time=1.2)
        self.play(FadeIn(rowa, rowb), run_time=0.5)
        sm = VGroup(*[M(c, 22, HI if c == "1" else LO).next_to(cells[i], DOWN, 0.2) for i, c in enumerate(total)])
        self.cue("take in the carry")
        spark = Dot(cells[31].get_center(), 0.1, color=CLK)
        names = VGroup(T("carry", 26, CLK).next_to(cells, DOWN, 0.95), arrow(RIGHT * 1.5, LEFT * 1.5, CLK).next_to(cells, DOWN, 0.75))
        names[0].next_to(names[1], DOWN, 0.12)
        self.play(FadeIn(names), spark.animate(rate_func=linear).move_to(cells[0]), LaggedStart(*[AnimationGroup(FadeIn(sm[i]), cells[i].animate.set_fill(CPU, 0.4)) for i in reversed(range(32))], lag_ratio=0.12), run_time=3.4)
        self.play(FadeOut(spark), run_time=0.2)
        self.cue("Nothing in there understands")
        eq = M(f"{int(A, 2)} + {int(B, 2)} = {int(total, 2)}", 40).to_edge(UP, buff=1.1)
        self.play(FadeIn(eq))
        self.cue("the pattern they settle into")
        self.play(Create(SurroundingRectangle(sm, color=HI, buff=0.12, corner_radius=0.08)))
        self.finish()


class S03(Narrated):
    number, repo = 3, None

    def construct(self):
        rng = np.random.default_rng(3)
        final = "01000000"
        adder = block("adder", 2.6, 1.6, CPU, 34).shift(LEFT * 1.6)
        ins = VGroup(*[arrow(adder.get_left() + LEFT * 1.3 + UP * y, adder.get_left() + UP * y, INK) for y in (0.4, -0.4)])
        out = arrow(adder.get_right(), adder.get_right() + RIGHT * 1.1, INK)
        shown = bits(final, 40, 0.5).next_to(out, RIGHT, 0.25)
        clock = ValueTracker(0)

        def settle():
            t = clock.get_value()
            r = np.random.default_rng(int(t * 24))
            s = "".join(c if t * 8 > (7 - i) + 1 or t >= 1 else str(r.integers(2)) for i, c in enumerate(final))
            return bits(s, 40, 0.5).move_to(shown)

        digits = always_redraw(settle)
        self.play(FadeIn(adder, ins, out), run_time=0.7)
        self.add(digits)
        track = Line(LEFT * 3, RIGHT * 3, color=FAINT, stroke_width=8).next_to(adder, DOWN, 0.9).set_x(0)
        ns = always_redraw(lambda: Line(track.get_start(), track.point_from_proportion(max(clock.get_value(), 0.01)), color=CLK, stroke_width=8))
        self.add(track, ns, T("a few billionths of a second", 28, CLK).next_to(track, DOWN, 0.25))
        self.play(clock.animate.set_value(0.72), run_time=self.until("the output is wrong"), rate_func=linear)
        wrong = T("still wrong", 32, BAD).next_to(shown, UP, 0.4)
        self.play(FadeIn(wrong), run_time=0.3)
        self.play(clock.animate.set_value(1), run_time=self.until("when to look at it"), rate_func=linear)
        self.play(FadeOut(wrong), FadeIn(T("now", 34, GOOD).next_to(shown, UP, 0.4)), run_time=0.4)
        digits.clear_updaters()
        ns.clear_updaters()

        self.cue("The first is a flip-flop")
        self.clear_all(0.5)
        ff = VGroup(box(1.9, 1.9, CPU, 0.14), path([-0.95, -0.75, 0], [-0.65, -0.55, 0], [-0.95, -0.35, 0], color=CLK))
        lab = T("flip-flop", 30).next_to(ff, UP, 0.25)
        D = [0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 0]
        width, x0 = 10.4, -4.4

        def wave(vals, y, c):
            step = width / len(vals)
            pts = []
            for i, v in enumerate(vals):
                pts += [[x0 + i * step, y + v * 0.6, 0], [x0 + (i + 1) * step, y + v * 0.6, 0]]
            return VMobject(color=c, stroke_width=4.5).set_points_as_corners(np.array(pts))

        self.play(FadeIn(ff, lab))
        self.cue("stores one bit")
        store = M("1", 60, HI).move_to(ff)
        self.play(FadeIn(store, scale=1.4), run_time=0.5)
        small = VGroup(ff, lab, store)
        self.cue("It ignores its input")
        self.play(small.animate.scale(0.6).to_edge(UP, buff=0.35), run_time=0.6)
        dw = wave(D, 0.9, INK)
        edges = [x0 + width * f for f in (0.125, 0.375, 0.625, 0.875)]
        qv = []
        for i in range(48):
            x = x0 + width * (i + 0.5) / 48
            passed = [e for e in edges if e <= x]
            qv.append(D[int((passed[-1] - x0) / width * 12 - 1e-6)] if passed else 0)
        qw = wave(qv, -2.6, HI)
        cw = VMobject(color=CLK, stroke_width=4.5).set_points_as_corners(np.array(sum([[[e - width / 8, -0.9, 0], [e, -0.9, 0], [e, -0.3, 0], [e + width / 8, -0.3, 0]] for e in edges], [])))
        names = VGroup(T("input", 28).move_to([-5.7, 1.2, 0]), T("clock", 28, CLK).move_to([-5.7, -0.6, 0]), T("stored", 28, HI).move_to([-5.7, -2.3, 0]))
        self.play(Create(dw, rate_func=linear), FadeIn(names[0]), run_time=1.6)
        self.cue("At one precise instant")
        flashes = VGroup(*[DashedLine([e, 1.7, 0], [e, -2.8, 0], color=CLK, stroke_width=2) for e in edges])
        self.play(Create(cw, rate_func=linear), FadeIn(names[1]), run_time=1.0)
        self.play(FadeIn(flashes), run_time=0.3)
        self.play(*[Flash([e, dw.get_y() + 0.0, 0], color=HI, line_length=0.2, flash_radius=0.3) for e in edges], run_time=0.7)
        self.cue("holds that value")
        self.play(Create(qw, rate_func=linear), FadeIn(names[2]), run_time=1.6)

        self.cue("The second is the clock")
        self.play(FadeOut(small, flashes, dw, qw, names), cw.animate.set_opacity(0), run_time=0.5)
        wv = clock_wave(7, 1.7, 0.8).shift(UP * 2)
        self.play(Create(wv, rate_func=linear), run_time=1.6)
        self.cue("every flip-flop takes its snapshot")
        farm = VGroup(*[box(0.42, 0.42, CPU, 0.15, r=0.06, stroke=2) for _ in range(75)]).arrange_in_grid(5, 15, buff=0.22).shift(DOWN * 1.1)
        self.play(FadeIn(farm, lag_ratio=0.01), run_time=0.6)
        for _ in range(3):
            self.play(farm.animate.set_fill(HI, 0.75), rate_func=there_and_back, run_time=0.6)

        self.cue("So the whole machine")
        self.clear_all(0.5)
        f1, f2 = (VGroup(box(0.7, 2.6, CLK, 0.35)) for _ in range(2))
        gates = VGroup(box(4.2, 2.6, CPU, 0.1), VGroup(*[(and_gate if (i + j) % 2 else xor_gate)(0.42) for i in range(3) for j in range(3)]).arrange_in_grid(3, 3, buff=(0.45, 0.22)))
        gl = T("gates", 28, CPU).next_to(gates, UP, 0.15)
        row = VGroup(f1, gates, f2).arrange(RIGHT, buff=0.9).shift(UP * 0.7)
        gl.next_to(gates, UP, 0.15)
        gl = VGroup(gl, *[T("flip-flops", 28, CLK).next_to(f, UP, 0.15) for f in (f1, f2)])
        links = VGroup(arrow(f1.get_right(), gates.get_left(), INK), arrow(gates.get_right(), f2.get_left(), INK))
        back = path(f2.get_right(), f2.get_right() + RIGHT * 0.7, [f2.get_right()[0] + 0.7, -1.35, 0], [f1.get_left()[0] - 0.7, -1.35, 0], f1.get_left() + LEFT * 0.7, f1.get_left(), color=INK, tip=True)
        self.play(FadeIn(row, gl), Create(links), run_time=0.8)
        self.play(Create(back), run_time=0.6)
        lines = ("Flip-flops hold some values", "Those values run through", "The clock ticks", "Then it starts again")
        pulse = VGroup(*[Dot(radius=0.1, color=HI) for _ in range(3)]).arrange(DOWN, buff=0.4).move_to(f1)
        self.cue(lines[0])
        self.play(FadeIn(pulse), f1[0].animate.set_fill(HI, 0.6), run_time=0.4)
        self.cue(lines[1])
        self.play(pulse.animate.move_to(gates.get_right() + LEFT * 0.2), f1[0].animate.set_fill(CLK, 0.35), run_time=1.6)
        self.cue(lines[2])
        self.play(pulse.animate.move_to(f2), f2[0].animate.set_fill(HI, 0.6), run_time=0.5)
        self.cue(lines[3])
        self.play(FadeOut(pulse), f2[0].animate.set_fill(CLK, 0.35), ShowPassingFlash(back.copy().set_stroke(HI, 7), time_width=0.4), run_time=1.0)

        self.cue("At fifty million ticks")
        self.clear_all(0.5)
        r = ruler(9.6).shift(DOWN * 0.6)
        eq = VGroup(T("1 second", 34), T("÷", 34, DIM), T("50,000,000", 34, CLK), T("=", 34, DIM), T("20 nanoseconds", 34, CLK)).arrange(RIGHT, buff=0.25).to_edge(UP, buff=0.9)
        self.play(FadeIn(eq), run_time=0.7)
        self.play(Create(r[0]), FadeIn(r[1:]), run_time=1.2)
        self.cue("Everything between two ticks")
        ok = bar(r, 0, 16, "settled in time", GOOD)
        self.play(GrowFromEdge(ok[0], LEFT), FadeIn(ok[1]), run_time=1.2)
        self.cue("If the slowest path")
        late = bar(r, 0, 21, "21 ns: too late", BAD, 1)
        self.play(GrowFromEdge(late[0], LEFT), FadeIn(late[1]), run_time=1.2)
        self.cue("Remember that number")
        self.play(FadeOut(ok, late, eq), r.animate.scale(1.1).move_to(ORIGIN), run_time=0.7)
        self.play(Circumscribe(r[3], color=HI, buff=0.15), run_time=1.2)
        self.finish()
