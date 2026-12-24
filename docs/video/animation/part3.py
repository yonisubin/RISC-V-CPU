from kit import *


class Part3(PartCard):
    part, title = 3, "The architecture"


def chip_map():
    """The block diagram. Named parts are attributes."""
    g = VGroup()
    g.cpu = block("processor", 2.7, 2.0, CPU, 34)
    g.imem = block("instruction memory", 2.9, 1.1, MEM, 24).move_to([-4.3, 1.3, 0])
    g.dmem = block("data memory", 2.9, 1.1, MEM, 24).move_to([4.3, 1.3, 0])
    for m in (g.imem, g.dmem):
        m[1].shift(UP * 0.17)
        m.add(T("64 KB", 21, DIM).move_to(m[0]).shift(DOWN * 0.25))
    g.rom = block("boot program", 2.9, 0.75, CLK, 23).move_to([-4.3, -0.3, 0])
    g.dev = VGroup(*[block(n, 2.4, 0.8, DEV, 25).move_to([x, -2.35, 0]) for n, x in (("timer", -3), ("serial port", 0), ("16 pins", 3))])
    cl, cr, cb = g.cpu.get_left(), g.cpu.get_right(), g.cpu.get_bottom()
    g.w1 = DoubleArrow(g.imem.get_right() + DOWN * 0.1, cl + UP * 0.6, color=MEM, buff=0.06, stroke_width=4, tip_length=0.16)
    g.w2 = DoubleArrow(g.dmem.get_left() + DOWN * 0.1, cr + UP * 0.6, color=MEM, buff=0.06, stroke_width=4, tip_length=0.16)
    g.w3 = arrow(g.rom.get_right(), cl + DOWN * 0.3, CLK)
    y = -1.5
    g.bus = VGroup(Line(cb, [0, y, 0]), Line([-3, y, 0], [3, y, 0]), *[Line([d.get_x(), y, 0], d.get_top()) for d in g.dev]).set_stroke(DEV, 4)
    g.add(g.cpu, g.imem, g.dmem, g.rom, g.dev, g.w1, g.w2, g.w3, g.bus)
    return g


class S06(Narrated):
    number, repo = 6, "rtl/soc/soc.sv"

    def construct(self):
        m = chip_map().shift(UP * 0.35)
        edge = DashedVMobject(box(12.6, 6.1, INK, 0, r=0.2, stroke=2.5).move_to([0, 0.15, 0]), num_dashes=90)
        self.play(Create(edge), run_time=1.0)
        self.cue("The processor sits in the middle")
        self.play(FadeIn(m.cpu, scale=1.2))
        self.cue("one for instructions")
        self.play(FadeIn(m.imem), Create(m.w1), run_time=0.6)
        self.cue("one for data")
        self.play(FadeIn(m.dmem), Create(m.w2), run_time=0.6)
        self.cue("in the same tick")
        self.play(ShowPassingFlash(m.w1.copy().set_stroke(HI, 9), time_width=0.6), ShowPassingFlash(m.w2.copy().set_stroke(HI, 9), time_width=0.6), run_time=1.0)
        self.cue("a very small permanent memory")
        self.play(FadeIn(m.rom), Create(m.w3), run_time=0.6)
        for phrase, i in (("A timer", 0), ("A serial port", 1), ("sixteen general", 2)):
            self.cue(phrase)
            self.play(FadeIn(m.dev[i], shift=UP * 0.15), *([Create(m.bus[:2])] if i == 0 else []), Create(m.bus[2 + i]), run_time=0.6)

        self.cue("How does a program control them")
        self.clear_all(0.5)
        slots = [("0000_0000", "instructions", MEM, 2.0), ("0001_0000", "boot", CLK, 1.2), None, ("0200_0000", "timer", DEV, 1.4), None, ("1000_0000", "data", MEM, 1.8), None, ("2000_0000", "serial", DEV, 1.4), ("2000_1000", "pins", DEV, 1.2), None]
        street = VGroup(*[VGroup(DashedVMobject(box(0.75, 1.1, FAINT, 0, r=0.05), num_dashes=22)) if s is None else block(s[1], s[3], 1.1, s[2], 24) for s in slots]).arrange(RIGHT, buff=0.08)
        doors = VGroup(*[M("0x" + s[0], 17, DIM).next_to(b, DOWN, 0.14 + 0.3 * (i % 2)) for i, (s, b) in enumerate(zip(slots, street)) if s])
        self.play(LaggedStart(*[FadeIn(b, shift=UP * 0.2) for b in street], lag_ratio=0.08), run_time=1.3)
        self.cue("Every device has its own addresses")
        self.play(FadeIn(doors, lag_ratio=0.1), run_time=0.9)

        def send(code, target, note, c):
            t = VGroup(box(5.4, 0.62, c, 0.2), M(code, 23)).move_to([0, 2.5, 0])
            n = T(note, 28, c).move_to([0, -2.1, 0])
            self.play(FadeIn(t, shift=DOWN * 0.2), run_time=0.5)
            self.play(Create(arrow(t.get_bottom(), target.get_top(), c), run_time=0.6), target[0].animate.set_fill(c, 0.5) if c != BAD else target.animate.set_color(BAD))
            self.play(FadeIn(n), run_time=0.4)
            return VGroup(t, n, self.mobjects[-2])

        self.cue("Store a number at one address")
        a = send("store 7 at 0x1000_0000", street[5], "kept in memory", MEM)
        self.cue("Store it at another")
        self.play(*[FadeOut(x) for x in self.mobjects if x is not self.tag and x not in (street, doors) and x not in list(street) and x not in list(doors)], street[5][0].animate.set_fill(MEM, 0.14), run_time=0.3)
        send("store 'H' at 0x2000_0000", street[7], "sent down the wire", DEV)
        self.cue("nothing at all")
        self.play(*[FadeOut(x) for x in self.mobjects if x is not self.tag and x not in (street, doors) and x not in list(street) and x not in list(doors)], street[7][0].animate.set_fill(DEV, 0.14), run_time=0.3)
        send("load from 0x3000_0000", street[9], "nothing here: error", BAD)
        self.finish()


class S07(Narrated):
    number, repo = 7, "tb/ref/core_single.sv, rtl/core/alu.sv"

    def construct(self):
        p = pipeline().shift(UP * 0.6)
        icons = VGroup(
            VGroup(box(1.1, 0.75, MEM, 0.25), T("memory", 18)), bits("0110", 30, 0.4), xor_gate(0.55),
            VGroup(box(1.1, 0.75, MEM, 0.25), T("data", 18)), registers(4, 3, 0.26, 0.18))
        for ic, st in zip(icons, p.stages):
            ic.move_to(st[0])
        says = ["read the instruction", "what does it say?", "do the arithmetic", "exchange data", "store the result"]
        notes = VGroup(*[T(t, 21, DIM).next_to(s[0], DOWN, 0.2) for t, s in zip(says, p.stages)])
        for i, w in enumerate(("Fetch", "Decode", "Execute", "Memory: if", "And write back")):
            self.cue(w)
            self.play(FadeIn(p.stages[i], icons[i], notes[i], shift=RIGHT * 0.15), run_time=0.6)

        self.cue("Most of the real work")
        self.clear_all(0.5)
        frame = box(9.4, 5.4, CPU, 0.04).shift(UP * 0.1)
        self.play(FadeIn(frame), FadeIn(T("Execute", 32, CPU).next_to(frame.get_top(), DOWN, 0.15)), run_time=0.6)
        ys = (1.25, 0, -1.25)
        units = VGroup(*[block(n, 3.3, 0.9, c, 25) for n, c in (("add, subtract, compare", GOOD), ("shift", HI), ("logic", BNE))])
        for u, y in zip(units, ys):
            u.move_to([-0.3, y, 0])
        ins = VGroup(*[VGroup(M(v, 28), Line([-6.0, y, 0], [-3.4, y, 0], color=INK, stroke_width=3)) for v, y in (("12", 0.5), ("5", -0.5))])
        for i in ins:
            i[0].next_to(i[1], LEFT, 0.12)
        rail = VGroup(*[path([-3.4, y, 0], [x, y, 0], [x, u - 0.0 + d, 0], [-1.95, u + d, 0], color=INK, width=2.5) for y, x, d in ((0.5, -3.1, 0.15), (-0.5, -2.7, -0.15)) for u in ys])
        sel = Polygon([2.4, 1.7, 0], [3.1, 1.1, 0], [3.1, -1.1, 0], [2.4, -1.7, 0], color=CLK, stroke_width=4, fill_color=CLK, fill_opacity=0.15)
        outs = VGroup(*[Line([1.35, y, 0], [2.4, y, 0], color=c, stroke_width=4) for y, c in zip(ys, (GOOD, HI, BNE))])
        res = VGroup(*[M(v, 26, c).next_to(o, UP, 0.08) for v, o, c in zip(("17", "384", "4"), outs, (GOOD, HI, BNE))])
        self.cue("The unit there has one adder")
        self.play(FadeIn(ins, rail), FadeIn(units[0]), run_time=0.7)
        self.cue("a shifter")
        self.play(FadeIn(units[1]), run_time=0.5)
        self.cue("a few logic")
        self.play(FadeIn(units[2]), run_time=0.5)
        self.cue("all work at the same time")
        self.play(*[u[0].animate.set_fill(opacity=0.45) for u in units], Create(outs), FadeIn(res), run_time=0.8)
        self.cue("a selector passes on")
        sl = T("selector", 22, CLK).next_to(sel, DOWN, 0.12)
        final = VGroup(Line([3.1, 0, 0], [5.3, 0, 0], color=GOOD, stroke_width=4), M("17", 34, GOOD).move_to([5.75, 0, 0]))
        self.play(FadeIn(sel, sl), run_time=0.5)
        self.play(Create(path([2.4, 1.25, 0], [3.1, 0, 0], color=GOOD, width=5)), Create(final[0]), FadeIn(final[1]), VGroup(outs[1:], res[1:]).animate.set_opacity(0.25), run_time=0.8)
        self.cue("gates can't be switched")
        self.play(*[Indicate(u, scale_factor=1.05, color=None) for u in units], run_time=1.0)

        self.cue("The first version of this processor")
        self.clear_all(0.5)
        q = pipeline().shift(UP * 1.1)
        r = VGroup(Line(LEFT * 6.2, RIGHT * 6.2, color=CLK, stroke_width=5), *[Line(DOWN * 0.2, UP * 0.2, color=CLK, stroke_width=5).move_to(x) for x in (LEFT * 6.2, RIGHT * 6.2)]).shift(DOWN * 1.1)
        rl = T("one tick, long enough for all five", 28, CLK).next_to(r, DOWN, 0.2)
        self.play(FadeIn(q.stages), FadeIn(T("the first version: one step", 34).to_edge(UP, buff=0.5)))
        self.play(Create(r), FadeIn(rl))
        tk = token(1).move_to(q.stages[0][0])
        self.cue("But the clock has to wait")
        self.play(FadeIn(tk), q.stages[0][0].animate.set_fill(CPU, 0.4), run_time=0.4)
        for i in range(1, 5):
            self.play(tk.animate.move_to(q.stages[i][0]), q.stages[i][0].animate.set_fill(CPU, 0.4), q.stages[i - 1][0].animate.set_fill(CPU, 0.05), run_time=0.75)
        self.cue("It proved that the building blocks")
        self.play(FadeOut(tk, r, rl), run_time=0.4)
        blocks = VGroup(*[VGroup(block(n, 2.3, 0.75, CPU, 23), check(s=0.26)).arrange(RIGHT, buff=0.15) for n in ("arithmetic unit", "registers", "decoder", "memory access")]).arrange(RIGHT, buff=0.3).shift(DOWN * 1.5)
        self.play(LaggedStart(*[FadeIn(b) for b in blocks], lag_ratio=0.2), run_time=1.3)
        self.finish()


class S08(Narrated):
    number, repo = 8, "rtl/core/core.sv"

    def construct(self):
        q = pipeline()
        self.play(FadeIn(q.stages))
        self.play(q.stages[2][0].animate.set_fill(HI, 0.5), *[q.stages[i].animate.fade(0.65) for i in (0, 1, 3, 4)], run_time=0.6)
        self.cue("A laundry has the same problem")
        self.clear_all(0.4)
        colors = (LW, ADD, BNE)
        jobs = ("wash", "dry", "fold")

        def chart(overlap):
            g = VGroup()
            for i, c in enumerate(colors):
                for j, n in enumerate(jobs):
                    x = (i + j) if overlap else (3 * i + j)
                    g.add(VGroup(box(1.12, 0.62, c, 0.35, r=0.06, stroke=2), T(n, 22)).move_to([x * 1.2, -i * 0.78, 0]))
            return g

        a = chart(False).move_to([0, 0.4, 0])
        loads = VGroup(*[T(f"load {i + 1}", 26, c).move_to([-6.1, a[i * 3].get_y(), 0]) for i, c in enumerate(colors)])
        a.shift(RIGHT * 0.6)
        tl = arrow([-5, -1.6, 0], [6, -1.6, 0], DIM)
        self.play(FadeIn(loads, tl), FadeIn(T("time", 24, DIM).next_to(tl, DOWN, 0.1)), LaggedStart(*[FadeIn(x) for x in a], lag_ratio=0.1), run_time=1.5)
        self.cue("before you start washing the next")
        b = chart(True).align_to(a, UL)
        self.play(Transform(a, b), run_time=1.2)

        self.cue("So we put a row")
        self.clear_all(0.5)
        p = pipeline().shift(UP * 0.4)
        self.play(FadeIn(p.stages), run_time=0.5)
        self.play(LaggedStart(*[GrowFromCenter(f) for f in p.flops], lag_ratio=0.2), FadeIn(T("flip-flops", 26, CLK).next_to(p.flops[0], DOWN, 0.3)), run_time=0.8)
        tick = VGroup(T("tick", 28, CLK), M("0", 34, CLK)).arrange(RIGHT, buff=0.2).to_edge(UP, buff=0.55)
        self.play(FadeIn(tick), run_time=0.3)
        live, order, n = {}, [0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2, 3], 0

        def step(rt=0.6):
            nonlocal n
            moves = []
            for k, (t, s) in list(live.items()):
                if s == 4:
                    moves.append(FadeOut(t, shift=RIGHT * 1.2))
                    del live[k]
                else:
                    live[k] = (t, s + 1)
                    moves.append(t.animate.move_to(p.stages[s + 1][0]))
            t = token(order[n]).move_to(p.stages[0][0])
            live[n] = (t, 0)
            n += 1
            self.play(*moves, FadeIn(t, shift=RIGHT * 1.0), Transform(tick[1], M(str(n), 34, CLK).move_to(tick[1], aligned_edge=LEFT)), p.flops.animate(rate_func=there_and_back).set_fill(HI, 1), run_time=rt)

        self.cue("Each instruction moves forward")
        for _ in range(5):
            step(0.75)
        self.cue("hold everything an instruction")
        bundle = VGroup(*[block(x, 2.3, 0.6, CLK, 23) for x in ("where it came from", "what it does", "its values")]).arrange(RIGHT, buff=0.3).shift(DOWN * 2.3)
        lines = VGroup(*[Line(p.flops[1].get_bottom(), x.get_top(), color=CLK, stroke_width=2) for x in bundle])
        for i, w in enumerate(("where it came from", "what it wants to do", "the values")):
            self.cue(w)
            self.play(Create(lines[i]), FadeIn(bundle[i]), run_time=0.5)
        self.cue("one now finishes on almost every tick")
        self.play(FadeOut(lines, bundle), run_time=0.3)
        done = VGroup(T("finished", 28, GOOD), M("0", 34, GOOD)).arrange(RIGHT, buff=0.2).shift(DOWN * 1.9 + RIGHT * 4.9)
        self.play(FadeIn(done), run_time=0.3)
        for k in range(5):
            step(0.7)
            self.play(Transform(done[1], M(str(k + 1), 34, GOOD).move_to(done[1])), run_time=0.2)

        self.cue("This is called a pipeline")
        self.play(FadeOut(tick, done), FadeIn(T("a pipeline", 42, CPU).to_edge(UP, buff=0.6)), run_time=0.6)
        self.cue("The program was written as if")
        self.clear_all(0.5)
        left = VGroup(*[token(i, 1.7) for i in range(4)]).arrange(RIGHT, buff=0.12).shift(UP * 1.7)
        right = VGroup(*[token(i, 3.4) for i in range(4)])
        for i, t in enumerate(right):
            t.move_to([-2.0 + i * 0.95, 0.15 - i * 0.68, 0])
        self.play(FadeIn(left, lag_ratio=0.2), FadeIn(T("what the program expects", 26, DIM).next_to(left, UP, 0.2)))
        self.cue("That's no longer true")
        self.play(FadeIn(right, lag_ratio=0.2), FadeIn(T("what really happens", 26, DIM).next_to(right[3], RIGHT, 0.4)))
        self.cue("the program can't tell")
        self.clear_all(0.4)
        self.play(Write(T("The program must never notice.", 46, HI)), run_time=1.0)
        self.finish()


class S09(Narrated):
    number, repo = 9, "rtl/core/core.sv"

    def stage_with(self, p, i, k):
        return token(k).move_to(p.stages[i][0])

    def construct(self):
        p = pipeline().shift(UP * 0.9)
        self.play(FadeIn(p), run_time=0.6)
        addi, bne = self.stage_with(p, 1, 2), self.stage_with(p, 0, 3)
        self.cue("One line of our program")
        self.play(FadeIn(addi), run_time=0.4)
        reg = VGroup(box(3.4, 0.85, CPU, 0.12), T("position", 25, DIM), M("100", 30)).move_to([-3.2, -2.1, 0])
        reg[1].move_to(reg[0]).shift(LEFT * 0.75)
        reg[2].move_to(reg[0]).shift(RIGHT * 0.9)
        rt = T("register a0", 22, CPU).next_to(reg, DOWN, 0.12)
        self.cue("The next line compares")
        self.play(FadeIn(bne), FadeIn(reg, rt), run_time=0.5)
        self.cue("when the comparison reaches execute")
        self.play(addi.animate.move_to(p.stages[3][0]), bne.animate.move_to(p.stages[2][0]), run_time=1.0)
        self.cue("still holds the old value")
        old = T("old value", 26, BAD).next_to(reg, RIGHT, 0.25)
        self.play(FadeIn(old), reg[0].animate.set_color(BAD), run_time=0.5)
        self.cue("the answer already exists")
        new = VGroup(box(0.95, 0.5, GOOD, 0.4), M("104", 24)).move_to(p.flops[2].get_top() + UP * 0.45)
        self.play(FadeIn(new, scale=1.4), p.flops[2].animate.set_fill(GOOD, 1), run_time=0.6)
        self.cue("So we add a shortcut")
        f, e = p.flops[2], p.stages[2][0]
        low = f.get_bottom()[1] - 0.55
        wire = path(f.get_bottom(), [f.get_x(), low, 0], [e.get_left()[0] + 0.3, low, 0], [e.get_left()[0] + 0.3, e.get_bottom()[1], 0], color=GOOD, width=7, tip=True)
        self.play(Create(wire), run_time=1.0)
        self.cue("This is called forwarding")
        self.play(FadeIn(T("forwarding", 34, GOOD).next_to(wire, DOWN, 0.2)), ShowPassingFlash(wire.copy().set_stroke(HI, 9), time_width=0.4), run_time=0.9)
        self.cue("no extra ticks")
        self.play(FadeIn(T("0 extra ticks", 30, GOOD).move_to([4.6, -2.1, 0])))

        self.cue("One case can't be fixed")
        self.clear_all(0.5)
        rows = [("lw", LW, [(0, "F"), (1, "D"), (2, "X"), (3, "M"), (4, "W")]), ("add", ADD, [(1, "F"), (2, "D"), (3, "X"), (4, "M"), (5, "W")])]
        g = VGroup()
        cw, x0 = 1.5, -3.6
        cell = {}
        for r, (n, c, cs) in enumerate(rows):
            g.add(M(n, 34, c).move_to([-5.6, 1.2 - r * 1.3, 0]))
            for col, l in cs:
                b = VGroup(box(cw * 0.92, 0.85, c, 0.22, r=0.06), T(l, 28)).move_to([x0 + col * cw, 1.2 - r * 1.3, 0])
                cell[r, l] = b
                g.add(b)
        ticks = VGroup(*[T(str(i + 1), 24, CLK).move_to([x0 + i * cw, 2.1, 0]) for i in range(7)], T("tick", 24, CLK).move_to([-5.6, 2.1, 0]))
        self.play(FadeIn(ticks), FadeIn(g, lag_ratio=0.05), run_time=1.0)
        key = T("F fetch    D decode    X execute    M memory    W write back", 23, DIM).to_edge(DOWN, buff=0.75)
        self.play(FadeIn(key), run_time=0.4)
        self.cue("near the end of the memory stage")
        d1 = Dot(cell[0, "M"].get_right() + LEFT * 0.1, 0.11, color=GOOD)
        self.play(FadeIn(d1, scale=2), run_time=0.4)
        self.cue("would need it at the start")
        d2 = Dot(cell[1, "X"].get_left() + RIGHT * 0.1, 0.11, color=BAD)
        self.play(FadeIn(d2, scale=2), run_time=0.4)
        self.cue("No wire can carry")
        bad = arrow(d1.get_center(), d2.get_center(), BAD, 5)
        self.play(GrowArrow(bad), run_time=0.5)
        no = VGroup(cross(s=0.5).move_to(bad), T("backwards in time", 28, BAD).move_to([5.3, 1.05, 0]))
        self.play(FadeIn(no), run_time=0.5)
        self.cue("So the hardware holds the add")
        self.play(FadeOut(bad, no, d2), run_time=0.3)
        self.play(*[cell[1, l].animate.shift(RIGHT * cw) for l in "XMW"], run_time=0.8)
        hold = VGroup(DashedVMobject(box(cw * 0.92, 0.85, ADD, 0, r=0.06), num_dashes=26), T("wait", 24, DIM)).move_to([x0 + 3 * cw, -0.1, 0])
        self.play(FadeIn(hold), run_time=0.4)
        self.cue("Then the number is there")
        ok = arrow(d1.get_center(), cell[1, "X"].get_left() + RIGHT * 0.15 + UP * 0.1, GOOD, 6)
        self.play(GrowArrow(ok), FadeIn(T("1 tick lost, right answer", 30, GOOD).move_to([0, -1.5, 0])), run_time=0.8)
        self.finish()


class S10(Narrated):
    number, repo = 10, "rtl/core/core.sv"

    def construct(self):
        b = token(3, 2.6, 0.9, 34).shift(LEFT * 4)
        up = VGroup(arrow(b.get_right(), [0.2, 1.4, 0], BNE, 5), T("back to the top?", 32, BNE).move_to([2.2, 1.4, 0]))
        dn = VGroup(arrow(b.get_right(), [0.2, -1.4, 0], INK, 5), T("carry on?", 32).move_to([1.6, -1.4, 0]))
        self.play(FadeIn(b))
        self.cue("Go back to the top")
        self.play(GrowArrow(up[0]), FadeIn(up[1]), run_time=0.5)
        self.cue("Or carry on")
        self.play(GrowArrow(dn[0]), FadeIn(dn[1]), run_time=0.5)
        self.cue("only known in execute")
        self.clear_all(0.4)
        p = pipeline().shift(UP * 0.4)
        t = token(3).move_to(p.stages[2][0])
        qs = VGroup(*[VGroup(DashedVMobject(box(1.5, 0.62, DIM, 0), num_dashes=30), T("?", 34, HI)).move_to(p.stages[i][0]) for i in (0, 1)])
        self.play(FadeIn(p, t), run_time=0.5)
        self.cue("two more instructions")
        self.play(FadeIn(qs, lag_ratio=0.4), run_time=0.7)
        self.cue("The processor guesses")
        self.clear_all(0.4)
        rule = VGroup(VGroup(T("jump backwards", 34, BNE), T("→", 34, DIM), T("guess yes", 34, GOOD)).arrange(RIGHT, buff=0.35), VGroup(T("jump forwards", 34), T("→", 34, DIM), T("guess no", 34, BAD)).arrange(RIGHT, buff=0.35)).arrange(DOWN, buff=1.4)
        for row in rule:
            level(VGroup(row[0], row[2]))
        loops = CurvedArrow([1.2, 0, 0], [-1.2, 0, 0], angle=PI / 1.3, color=BNE, stroke_width=5).next_to(rule[0], UP, 0.2)
        self.cue("a jump backwards")
        self.play(FadeIn(rule[0]), Create(loops), run_time=0.8)
        self.cue("For a jump forwards")
        self.play(FadeIn(rule[1]), run_time=0.5)

        self.cue("If the guess is wrong")
        self.clear_all(0.4)
        p = pipeline().shift(UP * 0.4)
        t = token(3).move_to(p.stages[2][0])
        w = VGroup(token(1).move_to(p.stages[0][0]), token(0).move_to(p.stages[1][0]))
        self.play(FadeIn(p, t, w), run_time=0.5)
        self.cue("are thrown away")
        self.play(w.animate.fade(0.6), *[Create(cross(s=0.6).move_to(x)) for x in w], run_time=0.6)
        self.cue("we lose two ticks")
        self.play(FadeIn(T("wrong guess: 2 ticks lost", 32, BAD).shift(DOWN * 1.6)))
        self.cue("it still loses one")
        self.play(FadeIn(T("right guess, jump taken: 1 tick lost", 32, HI).shift(DOWN * 2.3)))

        self.cue("Now we can count")
        self.clear_all(0.5)
        rows = [("lw", LW, "FDXMW"), ("add", ADD, " FD.XMW"), ("addi", ADDI, "  F.DXMW"), ("bne", BNE, "    FDXMW"), ("thrown away", DIM, "     F"), ("lw", LW, "      FDX")]
        cw, x0, y0 = 0.98, -3.2, 2.35
        chart = VGroup()
        for r, (n, c, s) in enumerate(rows):
            line = VGroup((M if n != "thrown away" else T)(n, 28 if n != "thrown away" else 24, c).move_to([x0 - 0.75, y0 - r * 0.72, 0], aligned_edge=RIGHT))
            for col, l in enumerate(s):
                if l == " ":
                    continue
                f = box(cw * 0.92, 0.58, c, 0.05 if l == "." else 0.25, r=0.05, stroke=2)
                line.add(VGroup(f, T("wait" if l == "." else l, 19 if l == "." else 25, DIM if l == "." or n == "thrown away" else INK)).move_to([x0 + col * cw, y0 - r * 0.72, 0]))
            chart.add(line)
        ticks = VGroup(*[T(str(i + 1), 24, CLK).move_to([x0 + i * cw, y0 + 0.62, 0]) for i in range(9)])
        self.play(FadeIn(ticks), run_time=0.3)
        self.cue("Our loop has four")
        self.play(LaggedStart(*[FadeIn(l) for l in chart[:4]], lag_ratio=0.25), run_time=1.2)
        self.cue("one tick of waiting")
        self.play(Circumscribe(VGroup(chart[1][3], chart[2][2]), color=HI, buff=0.05), run_time=0.9)
        self.cue("one for the jump")
        self.play(FadeIn(chart[4], chart[5]), run_time=0.6)
        self.cue("Six ticks for each number")
        br = BraceBetweenPoints([x0 - cw / 2, y0 - 5.6 * 0.72, 0], [x0 + 5.5 * cw, y0 - 5.6 * 0.72, 0], DOWN, color=HI)
        self.play(GrowFromCenter(br), FadeIn(T("4 + 1 + 1 = 6 ticks", 34, HI).next_to(br, DOWN, 0.12)), run_time=0.8)
        self.cue("in the simulator")
        self.play(FadeIn(VGroup(check(), T("measured: 6", 30, GOOD)).arrange(RIGHT, buff=0.2).move_to([4.6, -2.75, 0])), run_time=0.5)
        self.finish()


class S11(Narrated):
    number, repo = 11, "rtl/core/mul.sv, rtl/core/div.sv"

    def construct(self):
        self.play(FadeIn(VGroup(T("add", 36, GOOD), T("1 tick", 36)).arrange(RIGHT, buff=0.5).shift(UP * 0.5)), run_time=0.5)
        self.cue("Multiplying doesn't")
        self.play(FadeIn(VGroup(T("multiply", 36, CLK), T("more than 1", 36)).arrange(RIGHT, buff=0.5).shift(DOWN * 0.5)), run_time=0.5)
        self.cue("Think of multiplying on paper")
        self.clear_all(0.4)
        dx, y0 = 0.62, 2.6

        def num(s, y, shift=0, size=40):
            g = VGroup(*[M(c, size, HI if c == "1" else LO) for c in s])
            for i, m in enumerate(g):
                m.move_to([1.8 - (len(s) - 1 - i + shift) * dx, y, 0])
            return g

        a, b = num("1011", y0), num("1101", y0 - 0.7)
        side = VGroup(M("11", 34, DIM).move_to([4, y0, 0]), M("× 13", 34, DIM).move_to([3.75, y0 - 0.7, 0]))
        l1 = Line([-2.6, y0 - 1.1, 0], [2.2, y0 - 1.1, 0], color=DIM, stroke_width=3)
        self.play(FadeIn(a, b, side), Create(l1), FadeIn(T("×", 36, DIM).move_to([-1.0, y0 - 0.7, 0])))
        self.cue("You write one row")
        rows = VGroup(*[num("1011" if bit == "1" else "0000", y0 - 1.55 - 0.62 * i, i) for i, bit in enumerate("1011")])
        for i, r in enumerate(rows):
            self.play(Indicate(b[3 - i], color=HI), FadeIn(r, shift=DOWN * 0.2), run_time=0.5)
        self.cue("then add up the rows")
        l2 = Line([-2.6, y0 - 3.85, 0], [2.2, y0 - 3.85, 0], color=DIM, stroke_width=3)
        self.play(Create(l2), FadeIn(num("10001111", y0 - 4.3)), FadeIn(M("143", 34, GOOD).move_to([4, y0 - 4.3, 0])), run_time=0.7)
        self.cue("either the number itself")
        self.play(*[Indicate(rows[i], color=GOOD, scale_factor=1.05) for i in (0, 2, 3)], run_time=0.8)
        self.cue("or zero")
        self.play(Indicate(rows[1], color=BAD, scale_factor=1.05), run_time=0.6)

        self.cue("thirty two rows")
        self.clear_all(0.4)
        levels = [34, 23, 16, 11, 8, 6, 4, 3, 2]

        def lines(n):
            gap = min(0.145, 4.9 / max(n, 1))
            return VGroup(*[Line([-3.4 - 0.03 * (17 - i * 34 / n), 0, 0], [2.0 - 0.03 * (17 - i * 34 / n), 0, 0], color=interpolate_color(ManimColor(CPU), ManimColor(MEM), i / n), stroke_width=4).shift(UP * (n / 2 - i) * gap) for i in range(n)]).shift(UP * 0.3)

        cur = lines(34)
        count = VGroup(M("34", 52), T("rows", 30, DIM)).arrange(DOWN, buff=0.1).move_to([4.7, 0.6, 0])
        self.play(FadeIn(cur, lag_ratio=0.03), FadeIn(count), run_time=1.0)
        self.cue("the carry, travelling")
        car = VGroup(arrow([1.8, -2.75, 0], [-3.4, -2.75, 0], CLK, 5), T("carry: slow", 28, CLK).move_to([-0.8, -3.1, 0]))
        self.play(GrowArrow(car[0]), FadeIn(car[1]), run_time=1.0)
        self.cue("the multiplier puts it off")
        self.play(FadeOut(car), run_time=0.4)
        self.cue("three rows into two")
        rule = T("3 rows → 2 rows", 32, HI).to_edge(DOWN, buff=0.8)
        self.play(FadeIn(rule), run_time=0.3)
        each = max(0.35, self.until("only two rows are left") / 8 - 0.02)
        for n in levels[1:]:
            self.play(Transform(cur, lines(n)), Transform(count[0], M(str(n), 52).move_to(count[0])), run_time=each)
        self.cue("one ordinary addition")
        one = Line([-3.6, 0.3, 0], [2.0, 0.3, 0], color=GOOD, stroke_width=9)
        self.play(ReplacementTransform(cur, one), Transform(count[0], M("1", 52, GOOD).move_to(count[0])), run_time=0.7)
        self.cue("The whole thing takes three ticks")
        self.clear_all(0.4)
        steps = VGroup(*[VGroup(block(t, 3.3, 1.3, c, 27), T(f"tick {i + 1}", 26, CLK)).arrange(DOWN, buff=0.2) for i, (t, c) in enumerate((("collect the numbers", INK), ("34 rows → 2", CPU), ("one addition", GOOD)))]).arrange(RIGHT, buff=0.7)
        fl = VGroup(*[box(0.13, 1.6, CLK, 0.85, r=0.04, stroke=0).move_to([(steps[i].get_right()[0] + steps[i + 1].get_left()[0]) / 2, steps[0][0].get_y(), 0]) for i in range(2)])
        for i, w in enumerate(("one to collect", "one to squeeze", "one for the final")):
            self.cue(w)
            self.play(FadeIn(steps[i], *([fl[i - 1]] if i else [])), run_time=0.45)

        self.cue("Division is long division")
        self.clear_all(0.4)
        # 143 / 11 in binary, one quotient bit at a time
        top = VGroup(T("143 ÷ 11", 38, DIM), T("one binary digit per tick", 28, DIM)).arrange(DOWN, buff=0.15).to_edge(UP, buff=0.5)
        self.play(FadeIn(top), run_time=0.4)
        q = "00001101"
        rem, rows = 0, []
        for i, bit in enumerate("10001111"):
            rem = rem * 2 + int(bit)
            rows.append((rem, int(rem >= 11)))
            rem -= 11 * (rem >= 11)
        hdr = VGroup(*[T(x, 25, DIM) for x in ("bring down", "does 11 fit?", "answer so far")])
        xs = (-3.6, 0, 3.6)
        for h, x in zip(hdr, xs):
            h.move_to([x, 1.75, 0])
        self.play(FadeIn(hdr), run_time=0.3)
        table = VGroup()
        for i, (r_, fit) in enumerate(rows):
            y = 1.25 - i * 0.43
            table.add(VGroup(M(f"{r_:05b}", 26).move_to([xs[0], y, 0]), T("yes: subtract" if fit else "no", 24, GOOD if fit else DIM).move_to([xs[1], y, 0]), bits(q[: i + 1], 26).move_to([xs[2] - 0.8, y, 0], aligned_edge=LEFT)))
        self.play(LaggedStart(*[FadeIn(t) for t in table], lag_ratio=0.5), run_time=max(1.5, min(5, self.until("It takes thirty three"))))
        self.cue("It takes thirty three")
        self.play(FadeOut(table, hdr, top), run_time=0.3)
        n = ValueTracker(0)
        dial = always_redraw(lambda: VGroup(T("tick", 34, CLK), M(str(int(n.get_value())), 64, CLK)).arrange(RIGHT, buff=0.35).shift(UP * 1))
        cells = VGroup(*[box(0.28, 0.6, CLK, 0.08, r=0.04, stroke=1.5) for _ in range(33)]).arrange(RIGHT, buff=0.07).shift(DOWN * 0.5)
        self.add(dial, cells)
        self.play(n.animate.set_value(33), LaggedStart(*[c.animate.set_fill(CLK, 0.7) for c in cells], lag_ratio=0.5), run_time=2.0, rate_func=linear)
        dial.clear_updaters()
        self.cue("Programs divide far less")
        self.play(FadeIn(T("rare in programs, so small beats fast", 30).shift(DOWN * 1.9)))
        self.finish()


class S12(Narrated):
    number, repo = 12, "rtl/soc/sram_wrap.sv"

    def construct(self):
        mem = block("memory", 3.0, 2.0, MEM, 34).shift(RIGHT * 3 + UP * 0.3)
        self.play(FadeIn(mem))
        self.cue("You give it an address")
        a = VGroup(box(2.2, 0.7, HI, 0.3), T("address", 26)).move_to([-4.4, 0.8, 0])
        t1, t2 = T("tick 1", 28, CLK).next_to(a, LEFT, 0.3), T("tick 2", 28, CLK)
        self.play(FadeIn(a, t1), run_time=0.3)
        self.play(a.animate.move_to(mem.get_left() + LEFT * 1.3 + UP * 0.5), run_time=0.8)
        self.cue("the data comes out")
        d = VGroup(box(2.2, 0.7, GOOD, 0.3), T("data", 26)).move_to(mem.get_left() + LEFT * 1.3 + DOWN * 0.5)
        self.play(FadeOut(a, target_position=mem), run_time=0.3)
        t2.move_to([t1.get_x(), -0.2, 0])
        self.play(FadeIn(d, target_position=mem), FadeIn(t2), run_time=0.4)
        self.play(d.animate.move_to([-4.4, -0.2, 0]).shift(RIGHT * 1.0), run_time=0.7)
        self.cue("one step ahead")
        self.clear_all(0.4)
        q = VGroup(*[VGroup(token(i, 2.0), T(s, 24, DIM)) for i, s in ((0, "arriving now"), (1, "already being asked for"))]).arrange(DOWN, buff=1.0)
        for g in q:
            g[1].next_to(g[0], RIGHT, 0.4)
        q.center()
        q[1][0].fade(0.4)
        self.play(FadeIn(q[0]), run_time=0.4)
        self.play(FadeIn(q[1]), Create(arrow(q[0][0].get_bottom(), q[1][0].get_top(), DIM)), run_time=0.5)
        self.cue("Loads and stores do the same")
        self.clear_all(0.4)
        p = pipeline().shift(UP * 1.0)
        m2 = block("memory", 3.4, 0.9, MEM, 28).shift(DOWN * 1.9).set_x((p.stages[2].get_x() + p.stages[3].get_x()) / 2)
        self.play(FadeIn(p, m2), run_time=0.5)
        self.cue("from the execute stage")
        self.play(GrowArrow(arrow(p.stages[2][0].get_bottom(), [p.stages[2].get_x(), m2.get_top()[1], 0], HI, 6)), FadeIn(T("address", 26, HI).move_to([p.stages[2].get_x() - 0.95, -0.7, 0])), run_time=0.7)
        self.cue("the data arrives just as")
        self.play(GrowArrow(arrow([p.stages[3].get_x(), m2.get_top()[1], 0], p.stages[3][0].get_bottom(), GOOD, 6)), FadeIn(T("data", 26, GOOD).move_to([p.stages[3].get_x() + 0.75, -0.7, 0])), run_time=0.7)

        self.cue("It can also do only one thing")
        self.clear_all(0.4)
        im = block("instruction memory", 3.6, 2.6, MEM, 28).shift(RIGHT * 3.4)
        im[1].shift(RIGHT * 0.12)
        door = box(0.35, 0.9, HI, 0.8, r=0.03).move_to(im.get_left())
        f, l = block("fetch", 2.0, 0.75, CPU, 28).move_to([-4, 0.9, 0]), block("load", 2.0, 0.75, LW, 28).move_to([-4, -0.9, 0])
        self.play(FadeIn(im, door, f), FadeIn(T("one door", 26, HI).next_to(door, LEFT, 0.3)), run_time=0.5)
        af = arrow(f.get_right(), door.get_left() + UP * 0.2, CPU, 5)
        self.play(GrowArrow(af), run_time=0.4)
        self.cue("If a program loads")
        al = arrow(l.get_right(), door.get_left() + DOWN * 0.2, LW, 5)
        self.play(FadeIn(l), run_time=0.4)
        self.cue("fetching has to pause")
        self.play(FadeOut(af), f.animate.fade(0.6), FadeIn(T("waits 1 tick", 24, DIM).next_to(f, UP, 0.15)), GrowArrow(al), run_time=0.7)

        self.cue("And it stores thirty two bits")
        self.clear_all(0.4)
        cells = VGroup(*[VGroup(box(1.5, 1.5, MEM, 0.15), M(c, 60)) for c in "HELP"]).arrange(RIGHT, buff=0.15).shift(UP * 0.8)
        sw = VGroup(*[VGroup(Circle(0.24, color=DIM, stroke_width=4), Line(DOWN * 0.3, ORIGIN, color=DIM, stroke_width=4)).next_to(c, DOWN, 0.55) for c in cells])
        leads = VGroup(*[Line(c.get_bottom(), s[0].get_top(), color=DIM, stroke_width=3) for c, s in zip(cells, sw)])
        for s in sw:
            s[1].move_to(s[0])
        eb = T("8 bits each", 26, DIM).next_to(cells, UP, 0.25)
        self.play(FadeIn(cells, eb), run_time=0.6)
        self.cue("four separate write switches")
        self.play(FadeIn(sw, leads), FadeIn(T("write switches", 26, DIM).next_to(sw, DOWN, 0.3)), run_time=0.6)
        self.cue("The other three")
        self.play(sw[3].animate.set_color(HI), leads[3].animate.set_color(HI), cells[3][0].animate.set_color(HI), Transform(cells[3][1], M("L", 60, HI).move_to(cells[3][1])), run_time=0.8)
        self.finish()


class S13(Narrated):
    number, repo = 13, "rtl/soc/uart.sv, clint.sv, gpio.sv"

    def construct(self):
        chip, pc = block("our chip", 2.2, 1.3, CPU, 28).shift(LEFT * 5), block("a computer", 2.4, 1.3, INK, 28).shift(RIGHT * 4.9)
        wire = Line(chip.get_right(), pc.get_left(), color=DEV, stroke_width=5)
        self.play(FadeIn(chip, pc), Create(wire))
        self.cue("one bit after another")
        ds = VGroup(*[M(c, 34, HI if c == "1" else LO).move_to(chip.get_right() + RIGHT * 0.3 + UP * 0.35) for c in "00010010"])
        self.play(LaggedStart(*[m.animate(rate_func=linear).shift(RIGHT * 6.2) for m in ds], lag_ratio=0.12), run_time=2.4)
        self.play(FadeOut(ds), run_time=0.2)
        self.cue("Ours holds each bit")
        self.clear_all(0.4)
        frame = [("idle", 1), ("start", 0), *[(c, int(c)) for c in "00010010"], ("stop", 1)]
        w, x0, h, y = 1.12, -6.2, 1.5, 0.2
        pts, labels, mids = [], VGroup(), VGroup()
        for i, (n, v) in enumerate(frame):
            pts += [[x0 + i * w, y + v * h, 0], [x0 + (i + 1) * w, y + v * h, 0]]
            labels.add(T(n, 25, {"start": BAD, "stop": GOOD, "idle": DIM}.get(n, HI if v else LO)).move_to([x0 + (i + 0.5) * w, y - 0.45, 0]))
            if i:
                mids.add(Line([x0 + (i + 0.5) * w, y - 0.15, 0], [x0 + (i + 0.5) * w, y + h + 0.15, 0], color=CLK, stroke_width=3))
        sig = VMobject(color=DEV, stroke_width=6).set_points_as_corners(np.array(pts, float))
        br = BraceBetweenPoints([x0 + 2 * w, y + h + 0.2, 0], [x0 + 3 * w, y + h + 0.2, 0], UP, color=CLK)
        self.play(FadeIn(br), FadeIn(T("434 ticks", 28, CLK).next_to(br, UP, 0.1)), Create(sig[0:]), run_time=1.6)
        self.cue("A low start bit")
        self.play(FadeIn(labels[0:2]), run_time=0.4)
        self.cue("eight bits follow")
        self.play(FadeIn(labels[2:10], lag_ratio=0.1), run_time=0.7)
        self.cue("a high stop bit")
        self.play(FadeIn(labels[10]), run_time=0.4)
        self.cue("in the middle of each bit")
        self.play(LaggedStart(*[Create(m) for m in mids], lag_ratio=0.1), run_time=1.2)
        self.cue("Sixteen received letters")
        q = VGroup(*[box(0.6, 0.6, DEV, 0.12, r=0.05, stroke=2) for _ in range(16)]).arrange(RIGHT, buff=0.08).shift(DOWN * 2.2)
        let = VGroup(*[M(c, 28).move_to(b) for c, b in zip("HELLO", q)])
        self.play(FadeIn(q), LaggedStart(*[FadeIn(l, shift=LEFT * 0.4) for l in let], lag_ratio=0.2), run_time=1.2)

        self.cue("The timer counts microseconds")
        self.clear_all(0.4)
        n = ValueTracker(960)
        now = always_redraw(lambda: VGroup(T("time now", 32, DEV), M(str(int(n.get_value())), 56)).arrange(DOWN, buff=0.25).move_to([-2.8, 0.3, 0]))
        self.add(now)
        al = VGroup(T("alarm", 32, HI), M("1000", 56)).arrange(DOWN, buff=0.25).move_to([2.8, 0.3, 0])
        t = self.until("be alerted when")
        self.play(n.animate(rate_func=linear).set_value(985), Succession(Wait(t * 0.35), FadeIn(al)), run_time=t)
        self.play(n.animate(rate_func=linear).set_value(1000), run_time=1.2)
        now.clear_updaters()
        ring = Circle(1.5, color=HI, stroke_width=6).move_to(al)
        self.play(Create(ring), Flash(al, color=HI, flash_radius=1.7, line_length=0.4), run_time=0.7)

        self.cue("The sixteen pins")
        self.clear_all(0.4)
        pins = VGroup(*[VGroup(box(0.55, 0.9, DEV, 0.15, r=0.05), arrow(UP * 0.4, DOWN * 0.4, HI if i % 3 else CPU, 4).rotate(0 if i % 3 else PI)) for i in range(16)]).arrange(RIGHT, buff=0.12)
        for p in pins:
            p[1].next_to(p[0], DOWN, 0.15)
        self.play(FadeIn(pins, lag_ratio=0.05), run_time=0.8)
        self.play(FadeIn(VGroup(T("input", 28, CPU), T("output", 28, HI)).arrange(RIGHT, buff=1.0).shift(DOWN * 1.8)), run_time=0.4)
        self.cue("A button doesn't know")
        self.clear_all(0.4)
        hill = FunctionGraph(lambda x: 1.7 * np.exp(-x * x / 0.8), x_range=[-3, 3], color=INK, stroke_width=5).shift(LEFT * 3.2 + DOWN * 1.2)
        zero, one = T("0", 44, LO).move_to([-5.4, -1.7, 0]), T("1", 44, HI).move_to([-1.0, -1.7, 0])
        top = np.array([-3.2, 0.72, 0])
        ball = Dot(top, 0.18, color=BAD)
        self.play(Create(hill), FadeIn(zero, one), run_time=0.8)
        self.cue("hang between zero and one")
        self.play(FadeIn(ball, shift=DOWN * 0.5), FadeIn(T("undecided", 28, BAD).move_to([-3.2, 1.3, 0])), run_time=0.4)
        self.play(ball.animate.shift(RIGHT * 0.08), rate_func=wiggle, run_time=1.0)
        self.cue("two flip-flops in a row")
        ffs = VGroup(*[VGroup(box(1.2, 1.4, CLK, 0.2), T("flip-flop", 22)) for _ in range(2)]).arrange(RIGHT, buff=1.1).move_to([3.6, 0, 0])
        ar = VGroup(arrow(ffs[0].get_left() + LEFT * 0.9, ffs[0].get_left(), BAD), arrow(ffs[0].get_right(), ffs[1].get_left(), HI), arrow(ffs[1].get_right(), ffs[1].get_right() + RIGHT * 0.9, GOOD))
        self.play(FadeIn(ffs), Create(ar), run_time=0.8)
        self.cue("gives it a whole tick")
        slide = VMobject().set_points_smoothly([np.array([x, 1.7 * np.exp(-(x + 3.2) ** 2 / 0.8) - 1.2 + 0.18, 0]) for x in np.linspace(-3.1, -1.4, 9)])
        self.play(MoveAlongPath(ball, slide), FadeIn(T("one tick to settle", 26, HI).next_to(ffs, DOWN, 0.4)), run_time=1.2)
        self.play(ball.animate.set_color(GOOD), run_time=0.3)
        self.finish()


class S14(Narrated):
    number, repo = 14, "rtl/core/csr.sv, sw/boot"

    def construct(self):
        prog = VGroup(*[token(i % 4, 1.9, 0.52, 23) for i in range(7)]).arrange(DOWN, buff=0.1).shift(LEFT * 3.4)
        self.play(FadeIn(prog, lag_ratio=0.1))
        for phrase, w, y in (("The timer runs out", "timer", 1.4), ("A letter arrives", "a letter", 0.2), ("something impossible", "a mistake", -1.0)):
            self.cue(phrase)
            self.play(FadeIn(T(w, 32, HI if w != "a mistake" else BAD).move_to([3.2, y, 0]), shift=LEFT * 0.3), run_time=0.4)
        self.cue("the processor stops at a clean point")
        self.play(*[FadeOut(m) for m in self.mobjects if m is not self.tag and m is not prog and m not in prog.get_family()], run_time=0.4)
        y = (prog[3].get_y() + prog[4].get_y()) / 2
        mark = VGroup(Line([-5.1, y, 0], [-1.9, y, 0], color=HI, stroke_width=6), T("bookmark", 26, HI).move_to([-1.0, y, 0]))
        self.play(Create(mark[0]), FadeIn(mark[1]), run_time=0.5)
        self.cue("writes down where it was")
        note = VGroup(box(3.6, 1.2, HI, 0.12), VGroup(T("where: line 5", 25), T("why: timer", 25)).arrange(DOWN, buff=0.1, aligned_edge=LEFT)).move_to([3.4, 2.1, 0])
        self.play(FadeIn(note), run_time=0.5)
        self.cue("jumps to a piece of code")
        hd = block("handler", 3.0, 1.4, BNE, 34).move_to([3.4, -1.2, 0])
        go = CurvedArrow([-0.2, y, 0], hd.get_left() + UP * 0.2, angle=-PI / 5, color=BNE, stroke_width=5)
        self.play(FadeIn(hd), Create(go), run_time=0.7)
        self.cue("send it back")
        self.play(Create(CurvedArrow(hd.get_left() + DOWN * 0.4, prog[4].get_right() + RIGHT * 0.25, tip_length=0.25, angle=-PI / 5, color=GOOD, stroke_width=5)), run_time=0.8)

        self.cue("is the hard part")
        self.clear_all(0.4)
        p = pipeline().shift(UP * 0.9)
        tk = VGroup(*[token(i).move_to(p.stages[s][0]) for s, i in ((4, 2), (3, 3), (2, 0), (1, 1), (0, 1))])
        tk[3].become(VGroup(box(1.5, 0.62, MEM, 0.35), M("sw", 24)).move_to(tk[3]))
        self.play(FadeIn(p, tk), run_time=0.5)
        self.cue("Everything before the interruption")
        fin = Brace(VGroup(p.stages[3][0], p.stages[4][0]), DOWN, color=GOOD)
        fin = VGroup(fin, T("must finish", 28, GOOD).next_to(fin, DOWN, 0.1))
        self.play(FadeIn(fin), run_time=0.5)
        self.cue("Everything after it must leave")
        gone = Brace(VGroup(p.stages[0][0], p.stages[1][0]), DOWN, color=BAD)
        gone = VGroup(gone, T("must leave no trace", 28, BAD).next_to(gone, DOWN, 0.1))
        self.play(FadeIn(gone), run_time=0.5)
        self.cue("like a red tag")
        tag = VGroup(box(0.62, 0.34, BAD, 0.95, r=0.05), T("!", 24)).move_to(tk[2].get_corner(UR) + UP * 0.05)
        self.play(FadeIn(tag, scale=2), run_time=0.4)
        self.play(FadeOut(fin, gone), run_time=0.3)
        self.cue("travels with it")
        self.play(FadeOut(tk[0], shift=RIGHT), tk[1].animate.move_to(p.stages[4][0]), VGroup(tk[2], tag).animate.shift(RIGHT * (p.stages[3].get_x() - p.stages[2].get_x())), tk[3].animate.move_to(p.stages[2][0]), tk[4].animate.move_to(p.stages[1][0]), run_time=0.8)
        self.cue("no instruction behind a red tag")
        gate = VGroup(block("memory", 2.2, 0.8, MEM, 26).move_to([p.stages[2].get_x(), -2.5, 0]))
        ln = Line(p.stages[2][0].get_bottom(), gate.get_top(), color=MEM, stroke_width=5)
        self.play(FadeIn(gate, ln), Create(cross(s=0.55).move_to(ln)), run_time=0.6)

        self.cue("One question is left")
        self.clear_all(0.4)
        rng = np.random.default_rng(1)
        grid = lambda: VGroup(*[bits("".join(rng.choice(["0", "1"], 16)), 26, 0.55) for _ in range(8)]).arrange(DOWN, buff=0.2).set_opacity(0.55).shift(LEFT * 2.4)
        noise = grid()
        self.play(FadeIn(noise), FadeIn(T("memory at power-on: garbage", 28, DIM).next_to(noise, UP, 0.3)), run_time=0.5)
        self.cue("holds random garbage")
        for _ in range(5):
            new = grid()
            self.remove(noise)
            self.add(new)
            noise = new
            self.wait(0.25)
        self.cue("one small program is built out of gates")
        self.play(FadeIn(block("boot program", 3.2, 1.3, CLK, 30, fill=0.35).move_to([4.6, 0, 0]), scale=1.2), run_time=0.5)
        self.cue("It sends the letter R")
        self.clear_all(0.4)
        chip, pc = block("chip", 2.0, 3.6, CPU, 32).move_to([5.2, 0.2, 0]), block("computer", 2.0, 3.6, INK, 32).move_to([-5.2, 0.2, 0])
        self.play(FadeIn(chip, pc), run_time=0.4)

        def reply(c, col, y, why):
            t = VGroup(VGroup(Circle(0.36, color=col, stroke_width=4, fill_color=col, fill_opacity=0.25), M(c, 34)), T(why, 26, col))
            t[1].next_to(t[0], RIGHT, 0.2)
            t.move_to([2.6, y, 0])
            self.play(FadeIn(t), run_time=0.2)
            self.play(t.animate.move_to([-3.75, y, 0], aligned_edge=LEFT), run_time=0.7)
            return t

        reply("R", HI, 1.8, "ready")

        def parcel(y, bad=False):
            g = VGroup(*[VGroup(box(w, 0.6, c, 0.25, r=0.04, stroke=2), T(n, 21)) for n, w, c in (("address", 1.2, HI), ("length", 1.1, CLK), ("data", 1.8, MEM), ("checksum", 1.3, GOOD))]).arrange(RIGHT, buff=0.05)
            if bad:
                g[2][0].set_color(BAD)
            return g.move_to([-1.2, y, 0])

        self.cue("sends the real program in pieces")
        a = parcel(0.9)
        self.play(FadeIn(a), run_time=0.4)
        self.play(a.animate.shift(RIGHT * 2.3), run_time=0.8)
        self.cue("a number calculated from")
        self.play(Indicate(a[2], color=MEM), Indicate(a[3], color=GOOD), run_time=0.8)
        self.cue("it answers K")
        reply("K", GOOD, 0.1, "matches")
        self.cue("If not")
        b = parcel(-0.8, True)
        self.play(FadeIn(b), run_time=0.2)
        self.play(b.animate.shift(RIGHT * 2.3), run_time=0.4)
        reply("E", BAD, -1.6, "damaged: again")
        self.cue("it jumps to")
        self.play(chip[0].animate.set_fill(GOOD, 0.4), FadeIn(T("start the new program", 32, GOOD).move_to([0, -2.7, 0])), run_time=0.6)
        self.finish()
