from kit import *


class Part4(PartCard):
    part, title = 4, "Writing the hardware: RTL"


def code(lines, size=26, gap=0.52):
    """Code given as lists of (text, colour) pieces, one list per line."""
    out = VGroup()
    step = M("mmmmmmmmmm", size).width / 9.93
    for i, line in enumerate(lines):
        row, col = VGroup(), 0
        for text, color in line:
            if text.strip():
                lead = len(text) - len(text.lstrip())
                t = M(text.strip(), size, color)
                row.add(t.move_to([(col + lead) * step, -i * gap, 0], aligned_edge=LEFT))
            col += len(text)
        out.add(row)
    return out.center()


COUNTER = [
    [("always_ff", BNE), (" @(", DIM), ("posedge clk_i", CLK), (" or ", DIM), ("negedge rst_ni", BAD), (") begin", DIM)],
    [("  if (", DIM), ("!rst_ni", BAD), (") ", DIM), ("count_o <= '0;", BAD)],
    [("  else if (", DIM), ("en_i", HI), (") ", DIM), ("count_o <= count_o + 1'b1;", GOOD)],
    [("end", DIM)],
]


def counter_circuit():
    g = VGroup()
    g.ffs = VGroup(*[box(0.3, 0.62, CPU, 0.18, r=0.04, stroke=2) for _ in range(16)]).arrange(RIGHT, buff=0.09)
    g.ffs.shift(DOWN * 1.2)
    g.name = T("16 flip-flops", 24, CPU).next_to(g.ffs, UP, 0.14)
    g.add_ = block("+ 1", 1.3, 0.75, GOOD, 30, mono=True).move_to([4.9, -1.2, 0])
    l, r = g.ffs.get_left(), g.ffs.get_right()
    g.out = arrow(r, g.add_.get_left(), INK)
    g.back = path(g.add_.get_bottom(), [4.9, -2.5, 0], [l[0] - 0.7, -2.5, 0], [l[0] - 0.7, -1.2, 0], l + LEFT * 0.05, color=GOOD, tip=True)
    g.clk = VGroup(path([l[0] - 2.2, -1.78, 0], [r[0], -1.78, 0], color=CLK), T("clock", 24, CLK).move_to([l[0] - 2.7, -1.78, 0]))
    g.rst = VGroup(T("reset", 24, BAD).move_to([l[0] - 2.7, -0.75, 0]), path([l[0] - 2.2, -0.75, 0], [l[0] - 1.3, -0.75, 0], [l[0] - 1.3, -1.05, 0], [l[0] - 0.05, -1.05, 0], color=BAD, tip=True))
    g.en = VGroup(T("enable", 24, HI).next_to(g.add_, UP, 0.45), arrow(g.add_.get_top() + UP * 0.42, g.add_.get_top(), HI))
    g.add(g.ffs, g.name, g.add_, g.out, g.back, g.clk, g.rst, g.en)
    return g


class S15(Narrated):
    number, repo = 15, "asic/smoke/counter.sv"

    def construct(self):
        rng = np.random.default_rng(5)
        gates = VGroup(*[(and_gate if rng.random() < 0.5 else xor_gate)(0.2) for _ in range(330)]).arrange_in_grid(15, 22, buff=(0.16, 0.2))
        self.play(FadeIn(gates, lag_ratio=0.003), run_time=1.4)
        self.cue("The design is written as text")
        self.play(FadeOut(gates), FadeIn(T("SystemVerilog", 48, BNE)), run_time=0.6)
        self.cue("register transfer level")
        self.clear_all(0.3)
        a, b = (block(n, 2.2, 1.7, CLK, 30) for n in ("registers", "registers"))
        lg = block("logic", 2.8, 1.7, CPU, 32)
        VGroup(a, lg, b).arrange(RIGHT, buff=1.1)
        head = VGroup(T("RTL", 40, BNE), T("register transfer level", 32)).arrange(RIGHT, buff=0.4).to_edge(UP, buff=0.9)
        self.play(FadeIn(head, a, b), run_time=0.5)
        self.cue("what happens to the values")
        self.play(FadeIn(lg), GrowArrow(arrow(a.get_right(), lg.get_left(), INK)), GrowArrow(arrow(lg.get_right(), b.get_left(), INK)), run_time=0.7)

        self.cue("Here's a complete example")
        self.clear_all(0.4)
        c = code(COUNTER, 28).shift(UP * 1.9)
        circ = counter_circuit()
        self.play(FadeIn(c.set_opacity(0.35)), run_time=0.6)
        self.cue("On every rising edge")
        self.play(c[0].animate.set_opacity(1), FadeIn(circ.clk, circ.ffs, circ.name), run_time=0.7)
        self.cue("if reset is active")
        self.play(c[1].animate.set_opacity(1), FadeIn(circ.rst), run_time=0.6)
        self.cue("if counting is enabled")
        self.play(c[2][:4].animate.set_opacity(1), FadeIn(circ.en, circ.add_), run_time=0.6)
        self.cue("the count becomes itself plus one")
        self.play(c[2:].animate.set_opacity(1), FadeIn(circ.out), Create(circ.back), run_time=0.9)
        self.cue("It looks like a program")
        self.play(Circumscribe(c, color=DIM, buff=0.15), run_time=1.0)
        self.cue("Nothing runs it from top")
        sweep = arrow(c.get_corner(UL) + LEFT * 0.5, c.get_corner(DL) + LEFT * 0.5, DIM, 5)
        self.play(GrowArrow(sweep), run_time=0.5)
        self.play(Create(cross(s=0.5).move_to(sweep)), run_time=0.4)
        self.cue("sixteen flip-flops to hold")
        self.play(Indicate(circ.ffs, color=HI, scale_factor=1.06), run_time=0.8)
        self.cue("an adder that always")
        self.play(Indicate(circ.add_, color=None, scale_factor=1.2), run_time=0.8)
        self.cue("a clock that decides")
        self.play(Indicate(circ.clk, color=HI, scale_factor=1.03), run_time=0.8)
        self.cue("If I write two such blocks")
        self.clear_all(0.4)
        two = VGroup(*[VGroup(box(4.6, 2.3, CPU, 0.1), T("counter", 28, CPU), M("0000", 50)) for _ in range(2)]).arrange(RIGHT, buff=1)
        for t in two:
            t[1].next_to(t[0].get_top(), DOWN, 0.2)
            t[2].move_to(t[0]).shift(DOWN * 0.2)
        self.play(FadeIn(two), run_time=0.4)
        k = 0
        while self.now < self.length - 1.6:
            k += 1
            self.play(*[Transform(t[2], M(f"{k:04d}", 50, HI).move_to(t[2])) for t in two], *[t[0].animate(rate_func=there_and_back).set_stroke(CLK, 6) for t in two], run_time=0.45)
            self.wait(0.2)
        self.finish()


class S16(Narrated):
    number, repo = 16, "rtl/"

    def construct(self):
        core = ["alu", "decoder", "regfile", "branch", "mul", "div", "fetch", "csr", "immgen", "load_align", "store_align"]
        soc = ["memory", "sram_wrap", "boot_rom", "uart", "clint", "gpio", "periph", "rst_sync"]
        say = {"alu": "arithmetic", "decoder": "decodes", "regfile": "registers", "branch": "branches", "mul": "multiplies", "div": "divides", "fetch": "fetches", "uart": "serial port", "clint": "timer", "gpio": "pins", "memory": "memory", "boot_rom": "boot program"}

        def tile(n, c):
            t = block(n, 1.85, 0.85, c, 20, mono=True)
            if n in say:
                t[1].shift(UP * 0.14)
                t.add(T(say[n], 17, DIM).move_to(t[0]).shift(DOWN * 0.2))
            return t

        ct = {n: tile(n, CPU) for n in core}
        st = {n: tile(n, MEM if n in ("memory", "sram_wrap", "boot_rom") else DEV) for n in soc}
        left = VGroup(*ct.values()).arrange_in_grid(4, 3, buff=0.18).move_to([-3.3, -0.25, 0])
        right = VGroup(*st.values()).arrange_in_grid(4, 2, buff=0.18).move_to([4.0, -0.25, 0])
        big, small = SurroundingRectangle(left, color=CPU, buff=0.25, corner_radius=0.12), SurroundingRectangle(right, color=DEV, buff=0.25, corner_radius=0.12)
        n1, n2 = M("core.sv", 28, CPU).next_to(big, UP, 0.12), M("soc.sv", 28, DEV).next_to(small, UP, 0.12)
        num = VGroup(T("22 files", 44, HI), T("about 2,100 lines", 34)).arrange(DOWN, buff=0.25)
        self.cue("twenty two files")
        self.play(FadeIn(num[0]), run_time=0.5)
        self.cue("about two thousand one hundred")
        self.play(FadeIn(num[1]), run_time=0.5)
        self.cue("Each block has one job")
        self.play(FadeOut(num), run_time=0.4)
        for w, n in (("One does the arithmetic", "alu"), ("One decodes", "decoder"), ("One holds the registers", "regfile"), ("One decides whether", "branch")):
            self.cue(w)
            self.play(FadeIn(ct[n], scale=1.2), run_time=0.45)
        self.cue("the multiplier")
        self.play(LaggedStart(*[FadeIn(ct[n], scale=1.2) for n in ("mul", "div", "fetch", "csr", "immgen", "load_align", "store_align")], lag_ratio=0.25), run_time=1.6)
        self.play(LaggedStart(*[FadeIn(t, scale=1.2) for t in st.values()], lag_ratio=0.1), run_time=0.9)
        self.cue("The largest, called core")
        self.play(Create(big), FadeIn(n1), run_time=0.7)
        self.play(Create(small), FadeIn(n2), run_time=0.5)

        self.cue("The memory is described in just one file")
        self.clear_all(0.4)
        frame = box(4.2, 3.4, MEM, 0.05).shift(UP * 0.2)
        wires = VGroup(*[Line([-6, y, 0], [-2.1, y, 0], color=INK, stroke_width=3) for y in (1.2, 0.5, -0.2, -0.9)], *[Line([2.1, y, 0], [6, y, 0], color=INK, stroke_width=3) for y in (0.8, -0.5)])
        fn = M("sram_wrap.sv", 26, MEM).next_to(frame, UP, 0.15)
        self.play(FadeIn(frame, wires, fn), run_time=0.5)
        self.cue("it's a simple model")
        model = VGroup(*[M(x, 22) for x in ("logic [31:0] mem [16384];", "rdata <= mem[addr];")]).arrange(DOWN, buff=0.25).scale_to_fit_width(3.7).move_to(frame)
        lab = T("for simulation", 28, DIM).next_to(frame, DOWN, 0.2)
        self.play(FadeIn(model, lab), run_time=0.5)
        self.cue("swapped for another")
        macros = VGroup(*[box(0.8, 1.3, MEM, 0.45, r=0.04) for _ in range(8)]).arrange_in_grid(2, 4, buff=0.12).move_to(frame)
        self.play(FadeOut(model, shift=UP * 0.8), FadeIn(macros, shift=UP * 0.8), FadeOut(lab), FadeIn(T("for the chip: 8 real memory blocks", 28, MEM).move_to(lab)), run_time=1.0)
        self.cue("nothing else has to change")
        self.play(wires.animate(rate_func=there_and_back).set_color(GOOD), run_time=1.2)

        self.cue("The decoder shows another habit")
        self.clear_all(0.4)
        dec = block("decoder", 2.6, 2.6, CPU, 32).shift(LEFT * 1.4)
        lights = VGroup(*[Circle(0.17, color=GOOD, stroke_width=2, fill_color=GOOD, fill_opacity=0.8 if i in (0, 3, 4, 9, 14) else 0.08) for i in range(20)]).arrange_in_grid(5, 4, buff=0.24).move_to([2.7, 0.5, 0])
        ill = VGroup(Circle(0.2, color=BAD, stroke_width=3, fill_color=BAD, fill_opacity=0.05), T("illegal", 26, BAD)).arrange(RIGHT, buff=0.2).next_to(lights, DOWN, 0.45)
        bars = arrow(dec.get_right(), [1.6, 0, 0], INK)
        lt = T("control signals", 26, GOOD).next_to(lights, UP, 0.25)
        self.play(FadeIn(dec, lights, ill, bars, lt), run_time=0.5)
        self.cue("If it doesn't recognise")
        junk = bits("1101", 34).next_to(dec, LEFT, 1.4)
        self.play(FadeIn(junk, T("unknown", 26, BAD).next_to(junk, UP, 0.2)), GrowArrow(arrow(junk.get_right(), dec.get_left(), BAD)), run_time=0.5)
        self.cue("switches off every control")
        self.play(*[l.animate.set_fill(opacity=0.03).set_stroke(FAINT) for l in lights], run_time=0.6)
        self.cue("illegal")
        self.play(ill[0].animate.set_fill(opacity=1), Flash(ill[0], color=BAD), run_time=0.6)
        self.cue("So even garbage")
        safe = VGroup(*[VGroup(block(n, 1.9, 0.7, c, 24), check(s=0.26)).arrange(RIGHT, buff=0.15) for n, c in (("registers", CPU), ("memory", MEM))]).arrange(DOWN, buff=0.35).move_to([5.4, 0.3, 0])
        self.play(FadeIn(safe, T("unchanged", 26, GOOD).next_to(safe, DOWN, 0.25)), run_time=0.6)
        self.finish()


class S17(Narrated):
    number, repo = 17, "rtl/core/core.sv"

    def construct(self):
        one, two, me = GOOD, MEM, BNE
        c = code([
            [("if (", DIM), ("id_ex_q.instr[19:15]", me), (" != '0) begin", HI)],
            [("  if (", DIM), ("ex_mem_q.rd_we", one), (" && ", DIM), ("ex_mem_q.instr[11:7]", one), (" == ", DIM), ("id_ex_q.instr[19:15]", me), (")", DIM)],
            [("    rs1_ex = ", DIM), ("ex_mem_q.result;", one)],
            [("  else if (", DIM), ("mem_wb_q.rd_we", two), (" && ", DIM), ("mem_wb_q.instr[11:7]", two), (" == ", DIM), ("id_ex_q.instr[19:15]", me), (")", DIM)],
            [("    rs1_ex = ", DIM), ("mem_wb_q.data;", two)],
            [("end", DIM)],
        ], 25, 0.47)
        if c.width > 13:
            c.scale_to_fit_width(13)
        c.shift(UP * 2.0)
        p = pipeline(1.9, 1.0, 0.5).scale(0.92).shift(DOWN * 1.0)
        tk = VGroup(VGroup(box(1.25, 0.5, me, 0.4), T("me", 23)).move_to(p.stages[2][0]), VGroup(box(1.25, 0.5, one, 0.4), T("1 ahead", 23)).move_to(p.stages[3][0]), VGroup(box(1.25, 0.5, two, 0.4), T("2 ahead", 23)).move_to(p.stages[4][0]))
        self.play(FadeIn(c), run_time=0.8)
        self.cue("This is forwarding")
        self.play(FadeIn(p, tk), run_time=0.7)
        c.save_state()

        def show(*rows):
            return [r.animate.set_opacity(1 if i in rows else 0.28) for i, r in enumerate(c)]

        low = p.stages[2][0].get_bottom()[1]

        def wire(k, depth, x):
            f = p.flops[k]
            return path(f.get_bottom(), [f.get_x(), low - depth, 0], [p.stages[2].get_x() + x, low - depth, 0], [p.stages[2].get_x() + x, low, 0], color=one if k == 2 else two, width=6, tip=True)

        w1, w2 = wire(2, 0.45, 0.3), wire(3, 0.85, -0.3)
        self.cue("If the instruction one stage ahead")
        self.play(*show(1), Indicate(tk[1], color=None), run_time=0.7)
        self.cue("the same register")
        self.play(Circumscribe(c[1][4], color=HI, buff=0.06), Circumscribe(c[1][6 - 1] if len(c[1]) > 5 else c[1][-1], color=HI, buff=0.06), run_time=0.8)
        self.cue("take its result")
        self.play(*show(1, 2), Create(w1), run_time=0.7)
        self.cue("the instruction two stages")
        self.play(*show(3), Indicate(tk[2], color=None), run_time=0.7)
        self.cue("take that one")
        self.play(*show(3, 4), Create(w2), run_time=0.7)
        self.cue("use the value I already have")
        own = path(p.flops[1].get_center(), p.stages[2][0].get_left() + RIGHT * 0.15, color=me, width=6, tip=True)
        self.play(*show(5), Create(own), run_time=0.6)

        self.cue("The order matters")
        self.play(c.animate.set_opacity(1), FadeOut(own), run_time=0.4)
        self.cue("If both are about to write")
        v = VGroup(VGroup(M("t1 = 9", 24, one).next_to(p.flops[2], UP, 0.45)), VGroup(M("t1 = 5", 24, two).next_to(p.flops[3], UP, 0.45)))
        self.play(FadeIn(v), run_time=0.5)
        self.cue("the nearer one is newer")
        win = T("9 wins", 30, GOOD).next_to(w1, DOWN, 0.5).shift(LEFT * 2.1)
        self.play(FadeIn(win), fade_line(w2, 0.2), v[1].animate.set_opacity(0.3), Indicate(v[0], color=HI), run_time=0.8)
        self.cue("Swap those two lines")
        g1, g2 = VGroup(c[1][1:], c[2]), VGroup(c[3][1:], c[4])
        d = c[1].get_y() - c[3].get_y()
        dx = c[3][1].get_left()[0] - c[1][1].get_left()[0]
        self.play(g1[0].animate.shift(DOWN * d + RIGHT * dx), g1[1].animate.shift(DOWN * d), g2[0].animate.shift(UP * d + LEFT * dx), g2[1].animate.shift(UP * d), Transform(win, T("5: wrong", 30, BAD).move_to(win)), fade_line(w2, 1), fade_line(w1, 0.2), run_time=0.9)
        self.cue("wrong now and then")
        self.play(Indicate(win, color=BAD), run_time=0.7)
        self.cue("And there's a special case")
        self.play(g1[0].animate.shift(UP * d + LEFT * dx), g1[1].animate.shift(UP * d), g2[0].animate.shift(DOWN * d + RIGHT * dx), g2[1].animate.shift(DOWN * d), FadeOut(win, v, w1, w2), run_time=0.6)
        self.play(*show(0), run_time=0.4)
        self.cue("register zero always reads as zero")
        z = VGroup(block("register 0", 2.2, 0.75, HI, 26), M("= 0", 34, HI), T("always", 26, DIM)).arrange(RIGHT, buff=0.3).shift(DOWN * 2.6)
        self.play(FadeIn(z), run_time=0.5)
        self.cue("must never be forwarded")
        self.play(Circumscribe(c[0], color=HI, buff=0.1), run_time=1.0)
        self.cue("That's what this work is like")
        self.clear_all(0.5)
        self.cue("Each rule takes a line")
        self.play(FadeIn(VGroup(T("the rule: 1 or 2 lines", 40), T("the work: finding every case that needs one", 34, HI)).arrange(DOWN, buff=0.5)), run_time=0.8)
        self.finish()
