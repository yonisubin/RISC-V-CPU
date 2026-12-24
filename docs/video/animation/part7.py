from kit import *
from part3 import chip_map


class Part7(PartCard):
    part, title = 7, "Your turn"


class S31(Narrated):
    number, repo = 31, "README.md, Makefile"

    def construct(self):
        self.play(FadeIn(T("everything is in the repository", 36)), run_time=0.6)
        self.cue("One script installs")
        self.clear_all(0.4)
        term = box(11, 5.0, INK, 0.05, r=0.1).shift(UP * 0.2)
        self.play(FadeIn(term), run_time=0.3)
        cmds = [("One script installs", "tools/setup.sh", "install the tools"), ("One command runs", "make lint test", "check and test"), ("Another compiles", "make run-hello", "run a C program"), ("Two more turn", "make synth", "processor to gates"), ("take the counter", "make gds-smoke", "counter to layout")]
        for i, (w, c, m) in enumerate(cmds):
            if i:
                self.cue(w)
            y = 2.0 - i * 0.9
            line = VGroup(M("$", 32, GOOD).move_to([-4.9, y, 0]), M(c, 32).move_to([-4.4, y, 0], aligned_edge=LEFT), T(m, 28, DIM).move_to([1.6, y, 0], aligned_edge=LEFT))
            self.play(FadeIn(line, shift=RIGHT * 0.15), run_time=0.4)

        self.cue("build your own")
        self.clear_all(0.4)
        steps = [("Start with the counter", "counter", "layout passes", CLK), ("Then write the small blocks", "blocks", "unit tests", CPU), ("Connect them into", "one-step processor", "riscv-tests", CPU), ("cut it into five", "five stages", "same as Spike", BNE), ("Add forwarding", "forwarding, waits, guessing", "random programs", BNE), ("Then add interruptions", "interruptions", "trap tests", HI), ("multiplication", "multiply and divide", "multiply tests", HI), ("the devices", "devices and boot", "hello world", DEV), ("plant some bugs", "planted bugs", "all caught", BAD), ("At each step", "layout", "sign-off", GOOD)]
        T1, T2 = T("build", 25, DIM).move_to([-3.6, 3.3, 0]), T("prove it with", 25, DIM).move_to([3.2, 3.3, 0])
        self.play(FadeIn(T1, T2), run_time=0.3)
        for i, (w, n, t, c) in enumerate(steps):
            self.cue(w)
            y = 2.75 - i * 0.6
            b = block(n, 4.8, 0.5, c, 24)
            b.move_to([-3.2, y, 0])
            pr = VGroup(check(s=0.24).move_to([1.7, y, 0]), T(t, 25, GOOD).move_to([2.1, y, 0], aligned_edge=LEFT))
            self.play(FadeIn(b, shift=UP * 0.1), Create(Line(b.get_right(), [1.4, y, 0], color=FAINT, stroke_width=3)), FadeIn(pr), run_time=0.4)
        self.cue("a test that proves it")
        self.play(Circumscribe(T2, color=HI), run_time=0.8)
        self.finish()


class S32(Narrated):
    number, repo = 32, "docs/SPEC.md, docs/results.md"

    def construct(self):
        names = [("First came the specification", "specification", CPU), ("a counter that proved", "counter", CLK), ("Then a simple processor", "one step", CPU), ("Then the pipeline", "pipeline", BNE), ("Interruptions", "interruptions", HI), ("multiplication and", "multiply, divide", HI), ("Then the memories", "memories, devices", MEM), ("the boot program", "boot program", CLK), ("it said hello world", "hello world", GOOD), ("Then the speed tests", "speed tests", GOOD), ("the certification tests", "certification", GOOD), ("ten million", "10 million random", GOOD), ("the mathematical check", "mathematical check", GOOD), ("And then the layout", "layout", CPU)]
        g = VGroup(*[block(n, 2.6, 0.85, c, 24) for _, n, c in names]).arrange_in_grid(4, 4, buff=(0.55, 0.65)).shift(UP * 0.2)
        g[12:].shift(RIGHT * (g[8].get_x() - g[12].get_x()))
        for i, (w, _, _) in enumerate(names):
            self.cue(w)
            an = [FadeIn(g[i], scale=1.1)]
            if i % 4:
                an.append(GrowArrow(arrow(g[i - 1].get_right(), g[i].get_left(), DIM)))
            elif i:
                a, b = g[i - 1].get_bottom(), g[i].get_top()
                m = (a[1] + b[1]) / 2
                an.append(Create(path(a, [a[0], m, 0], [b[0], m, 0], b, color=DIM, tip=True)))
            self.play(*an, run_time=0.35)
        self.cue("sent us back")
        back = path(g[13].get_right(), [g[3].get_right()[0] + 0.35, g[13].get_y(), 0], [g[3].get_right()[0] + 0.35, g[3].get_y(), 0], g[3].get_right(), color=BAD, width=4, tip=True)
        self.play(Create(back), run_time=0.9)

        self.cue("What's left")
        self.clear_all(0.4)
        todo = [("A deeper run", "a deeper mathematical check", "further from the start"), ("The layout of the full chip", "the full chip's layout", "memories, pads, final checks"), ("And one more simulation", "simulating the finished gates", "instead of the text")]
        for i, (w, a, b) in enumerate(todo):
            self.cue(w)
            y = 1.7 - i * 1.3
            self.play(FadeIn(VGroup(Square(0.42, color=HI, stroke_width=4).move_to([-4.2, y, 0]), T(a, 34).move_to([-3.6, y + 0.18, 0], aligned_edge=LEFT), T(b, 25, DIM).move_to([-3.6, y - 0.32, 0], aligned_edge=LEFT))), run_time=0.4)
        self.cue("ready to go to a factory")
        self.play(FadeIn(T("then: the factory", 34, GOOD).move_to([0, -2.5, 0])), run_time=0.4)

        self.cue("Look back at what")
        self.clear_all(0.4)
        cx = lambda m: m.move_to([0, 0.3, 0])
        lab = lambda s: T(s, 34, HI).to_edge(DOWN, buff=1.0)
        from part1 import switch

        views = [("Switches make gates", cx(switch(True).scale(2)), "switches"), ("Gates add", cx(VGroup(and_gate(1.2), xor_gate(1.2)).arrange(RIGHT, buff=0.6)), "gates"),
                 ("Flip-flops remember", cx(VGroup(*[box(0.6, 1.0, CLK, 0.3) for _ in range(8)]).arrange(RIGHT, buff=0.2)), "flip-flops"),
                 ("a clock keeps", cx(clock_wave(6, 1.4, 0.8)), "clock"), ("Instructions tell", cx(program(28, False)), "instructions"), ("a pipeline keeps", cx(pipeline().scale(0.85)), "pipeline")]
        cur = None
        for w, m, s in views:
            self.cue(w)
            new = VGroup(m, lab(s))
            self.play(*([FadeOut(cur, scale=0.3)] if cur else []), FadeIn(new, scale=2.2), run_time=0.7)
            cur = new
        self.cue("There's no point where")
        new = chip_map().scale(0.9).shift(UP * 0.1)
        self.play(FadeOut(cur, scale=0.3), FadeIn(new, scale=2.2), run_time=0.9)
        self.cue("switches all the way up")
        self.play(FadeOut(new, scale=0.5), run_time=0.4)
        self.play(AddTextLetterByLetter(M("hello world", 60, INK)), run_time=1.0)
        self.finish()
