# Video script: a processor from scratch

The whole project explained, from a single switch to a checked chip layout, for someone who
knows what voltage, current, resistance and capacitance are, and nothing about processors.

- **Length:** about 37 minutes (5,620 spoken words at 150 per minute), in seven parts.
  Each part ends at a natural break, so it can also be released as a series.
- **Format:** each scene has the **narration**, to be read as written, and the **picture**
  that goes with it. The times are for the narration alone. Text in `code style` appears on
  screen exactly as shown.
- **Two running examples:** a four-line *program* that adds up a list of numbers (parts 2, 3
  and 5; one fixed colour per line), and a *counter*, the small circuit that is followed all
  the way from text to finished layout (parts 4 and 6).
- **Before recording:** some figures will change. See [Facts and sources](#facts-and-sources).

| Part | Scenes |
| --- | --- |
| 1. The basics | 1–3 |
| 2. The plan | 4–5 |
| 3. The architecture | 6–14 |
| 4. Writing the hardware: RTL | 15–17 |
| 5. Testing | 18–22 |
| 6. From text to silicon: layout and routing | 23–30 |
| 7. Your turn | 31–32 |

# Part 1: The basics

## 1. What this is (1:00)

**Narration**

This is the design of a computer processor. It's small: it handles thirty-two bits at a
time, and it's meant to run at fifty million steps a second. A phone does billions. But it's
a complete, working design. It runs programs written in C, it can talk to the outside world,
and it's being prepared for manufacture as a real silicon chip.

No chip has been made yet. Today the processor exists as a precise description, about two
thousand lines of it, and as a simulation that behaves the way the chip should.

We'll go through all of it. First, what the parts are and how they fit together. Then how
the design is written down, how it's tested, and how the text becomes a drawing that a
factory can use. And we'll look at what went wrong on the way, because that's where most of
the interesting decisions came from.

**Picture**

- Lines of the real source, `rtl/core/core.sv`, scroll past and shrink into a block labelled
  `processor`.
- Label under the block: `design and simulation: yes`, `manufactured chip: not yet`.
- A map of the journey that returns at the start of every part: `basics → plan →
  architecture → RTL → testing → layout → status`.

## 2. From a switch to arithmetic (1:30)

**Narration**

Start with a transistor. For our purposes it's a switch with no moving parts. A voltage on
one terminal decides whether current can flow between the other two.

We only use two voltages. High means one, low means zero. One of those is a bit.

Connect a few transistors and you get a gate: a tiny circuit whose output depends on its
inputs. Here's a real one from this project, called NAND. It's four transistors. Two of them
connect the output to ground, but only if both inputs are high. The other two connect it to
the supply in every other case. So the output is low only when both inputs are high.

Other gates work in the same way. AND gives a one only when both inputs are one.
Exclusive-OR gives a one when its inputs differ.

Now add two bits. One plus zero is one. One plus one is two, which in binary is written
one-zero: write zero, carry one. The digit you write down is exactly what exclusive-OR gives
you. The carry is exactly what AND gives you. So two gates can add.

Chain thirty-two of these together, letting each one also take in the carry from its
neighbour, and you can add numbers up to about four billion. Nothing in there understands
arithmetic. The voltages settle, and the pattern they settle into is the answer.

**Picture**

- A transistor drawn as a switch, closing when its control terminal goes high.
- The NAND gate: two switches in series down to ground, two in parallel up to `1.2 V`. Step
  through the four input combinations.
- Table building up row by row: `0+0=00`, `0+1=01`, `1+0=01`, `1+1=10`. The right digit
  lights the XOR gate, the left digit lights the AND gate.
- Thirty-two adder cells in a row, a carry rippling through them from right to left.

## 3. Remembering, and the clock (1:10)

**Narration**

Settling takes time. A few billionths of a second, but not zero. While the carries are still
moving, the output is wrong. So we need to know when to look at it.

That's the job of two more things. The first is a flip-flop, a circuit that stores one bit.
It ignores its input almost all the time. At one precise instant it takes a snapshot, and
holds that value until the next one.

The second is the clock, a signal that switches between low and high at a steady rate. Each
time it rises, every flip-flop takes its snapshot together.

So the whole machine works in steps. Flip-flops hold some values. Those values run through
gates and settle. The clock ticks, and the results are stored. Then it starts again.

At fifty million ticks a second, each step lasts twenty billionths of a second: twenty
nanoseconds. Everything between two ticks has to settle in that time. If the slowest path
needs twenty-one, the chip gives wrong answers. Remember that number. It comes back in
almost every part of this story.

**Picture**

- The adder from scene 2 with its output flickering, then steady.
- A flip-flop as a camera: the input changes freely, the output only changes on the flash.
- Loop: `flip-flops → gates → flip-flops`, with a clock wave running underneath.
- A 20 ns ruler between two clock edges. A green path ends inside it; a red one overshoots.
  This ruler is reused throughout.

# Part 2: The plan

## 4. Deciding what to build (1:30)

**Narration**

Before any design came a specification: a document that says exactly what the processor must
do. Next to it is a list of decisions, each with its reason. Here are the ones that shaped
everything else.

The target is a real chip, made with free and open-source tools only. A chip factory has its
own rulebook and its own catalogue of parts. Usually those are secret. A German research
institute called IHP publishes theirs, for a process called one hundred and thirty
nanometres. It's far from the newest, but anyone can design for it. It also offers a good
memory block. We need sixteen of them. With another open process we compared, it would have
taken two hundred and fifty-six.

That memory block then set the speed. On a hot chip with a low supply voltage, it needs
about nine nanoseconds to answer. At fifty million ticks a second, that's already almost half
of each step. So fifty was the target, and a hundred was ruled out from the start.

The work was split into ten milestones, and each one ends in a test that has to pass. The
first milestone wasn't the processor at all. It was a tiny counter, taken through every step
of chip layout. If the tools hadn't worked, we wanted to find out in the beginning, and not
after building a processor.

**Picture**

- Pages of `docs/SPEC.md` and `docs/decisions.md`.
- `16 blocks` against `256 blocks`, drawn to the same scale of count.
- The 20 ns ruler with a 9 ns bar labelled `memory` filling almost half of it.
- Milestone ladder: `0 tools`, `1 one-step processor`, `2 pipeline`, `3 hardening`,
  `4 interruptions`, `5 multiply and divide`, `6 full system`, `7 speed tests`, `8 chip
  layout`, `9 extras`. Rungs 3 and 8 are half lit, 9 is dark.

## 5. What a program is (1:15)

**Narration**

The processor needs something to tell it what to do.

A program is a list of instructions, and each instruction is just a number. Here's one:
thirty-two bits. The processor cuts it into fields. This part says "arithmetic". This part
says "add". These say which two values to use, and this one says where to put the result.

Those values live in registers. There are thirty-two of them, each holding one
thirty-two-bit number, right next to the arithmetic. Everything else sits in the main memory,
which is far larger but slower to reach.

What each pattern of bits means has to be agreed on, so that programs and processors fit
together. This project uses RISC-V, a public standard that anyone may build. That's why an
ordinary C compiler can already produce programs for it. Our processor knows fifty-seven
instructions.

Here's the program we'll follow. It adds up a list of numbers. Load the next number from
memory. Add it to the total. Move along to the next position. If we're not at the end, go
back to the top. Four instructions, around and around.

**Picture**

- `00000000001000001000000110110011`, then split into coloured fields:
  `0000000 | 00010 | 00001 | 000 | 00011 | 0110011`. Labels: `add` over the first and fourth
  fields, `register 2`, `register 1`, `result → register 3`, `arithmetic`.
- A grid of 32 registers beside the adder; a much bigger memory further away.
- The running example, in four colours, with the plain words beside the code:

  ```
  loop: lw   t0, 0(a0)       load the next number
        add  t1, t1, t0      add it to the total
        addi a0, a0, 4       move to the next position
        bne  a0, a1, loop    not at the end? go back
  ```

# Part 3: The architecture

## 6. The map of the chip (1:05)

**Narration**

Here's the whole chip from above, as a block diagram. The processor sits in the middle.
Around it is everything it needs to be useful.

There are two memories of sixty-four kilobytes each, one for instructions and one for data.
They have separate connections, so the processor can fetch an instruction and load a number
in the same tick. Beside them is a very small permanent memory with the program that runs
first.

Then there are three devices. A timer. A serial port, which sends and receives text. And
sixteen general-purpose pins, which can switch on a light or read a button.

How does a program control them? With the same loads and stores it uses for memory. Every
device has its own addresses. Store a number at one address, and it goes into memory. Store
it at another, and the serial port sends it down the wire. If a program uses an address where
there's nothing at all, the processor notices and reports an error.

**Picture**

- Block diagram: processor in the middle; `instruction memory 64 KB` and `data memory 64 KB`
  on separate paths; `boot program 4 KB`, `timer`, `serial port` and `16 pins` around it. A
  dashed outline marks the edge of the chip, with the clock, reset, serial and 16 pin
  connections crossing it.
- One long street of addresses with house numbers, in order: `0x0000_0000` instructions,
  `0x0001_0000` boot program, `0x0200_0000` timer, `0x1000_0000` data, `0x2000_0000` serial
  port, `0x2000_1000` pins. Empty lots between them: `nothing here → error`.

## 7. Five jobs (1:15)

**Narration**

To carry out one instruction, the processor does up to five jobs.

Fetch: read the instruction from memory. Decode: work out what it says, and read the
registers it needs. Execute: do the arithmetic. Memory: if it's a load or a store, exchange
the data. And write back: put the result into its register.

Most of the real work happens in execute. The unit there has one adder, which also subtracts
and compares, plus a shifter and a few logic operations. They all work at the same time, on
every instruction, and a selector passes on the one result that was asked for. That sounds
wasteful, but gates can't be switched in and out. They're always there.

The first version of this processor did all five jobs in one long step. That's simple, and
easy to get right. But the clock has to wait for all five, one after the other, before it can
tick. That version is still in the project. It isn't meant for the chip. It proved that the
building blocks worked before anything complicated was built on top of them.

**Picture**

- Five stages in a row: `Fetch`, `Decode`, `Execute`, `Memory`, `Write back`. The `add` line
  travels through all five during a single, long clock step.
- Zoom into Execute: two inputs feed `add / subtract / compare`, `shift` and `logic` all at
  once; a selector lets one through.
- Pull back: while one stage works, the other four are idle.

## 8. The pipeline (1:10)

**Narration**

Four of those five stages are always idle. A laundry has the same problem. You don't wait for
one load to be washed, dried and folded before you start washing the next.

So we put a row of flip-flops between the stages. Each instruction moves forward one stage per
tick, and a new one enters behind it. Five instructions are in progress at once. The flip-flops
between two stages hold everything an instruction needs to carry along: where it came from,
what it wants to do, and the values it's working on.

Each instruction still passes through all five stages. But one now finishes on almost every
tick, and the ticks can come much closer together, because each one only has to cover a single
job.

This is called a pipeline, and it's the heart of the design. It's also where the difficulty
starts. The program was written as if each instruction finishes before the next one begins.
That's no longer true, and the processor has to make sure the program can't tell.

**Picture**

- Laundry: washer, dryer, folding table, with three loads overlapping. Keep it short.
- The five stages again, with glowing dividers for the flip-flops. Five coloured instructions
  move one stage to the right on each tick, each carrying a small bundle of labels:
  `address`, `instruction`, `values`.
- Closing title: `The program must never notice.`

## 9. When instructions need each other (1:10)

**Narration**

Here's the trouble. One line of our program moves the position along. The next line compares
that position with the end of the list. But when the comparison reaches execute, the new
position hasn't been written back yet. The register still holds the old value.

We could wait two ticks. But look: the answer already exists. It was calculated a moment ago
and it's sitting in the flip-flops one stage ahead. So we add a shortcut, a set of wires that
carries it straight back. This is called forwarding, and it costs no extra ticks.

One case can't be fixed that way. We load a number and add it to the total straight after. The
load only gets its number from memory near the end of the memory stage, and the add would need
it at the start of that same tick. No wire can carry a value back in time.

So the hardware holds the add in place for one tick, and lets an empty slot pass through. Then
the number is there, and forwarding delivers it.

**Picture**

- `addi a0, a0, 4` in Memory and `bne a0, a1, loop` in Execute. The register grid shows the
  old `a0`. A bright wire runs from the flip-flops after Execute back to its input.
- `lw t0` and `add t1, t1, t0` one behind the other. A forwarding arrow would have to point
  left on the time axis; cross it out.
- Replay with the add held for one tick and an empty bubble moving on.

## 10. Guessing where to go (1:00)

**Narration**

The last line of the loop asks a question. Go back to the top, or carry on? The answer is only
known in execute. By then, two more instructions could have been fetched behind it. Which two
should they be?

The processor guesses. Its rule is simple: a jump backwards is probably a loop, and loops
usually repeat, so guess yes. For a jump forwards, guess no.

If the guess is wrong, the two instructions behind it are thrown away before they've changed
anything, and we lose two ticks. If it correctly guesses a jump, it still loses one, because it
only finds out where to go after decoding.

Now we can count. Our loop has four instructions. Add one tick of waiting for the load, and one
for the jump. Six ticks for each number in the list. And in the simulator, it's exactly six.

**Picture**

- A fork in the road at `bne`, with a sign: `backwards → yes`, `forwards → no`.
- Wrong guess: two instructions behind the branch turn grey and vanish.
- The full timing chart, one column per tick. `·` means held in place:

  | | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | `lw` | F | D | X | M | W | | | | |
  | `add` | | F | D | · | X | M | W | | |
  | `addi` | | | F | · | D | X | M | W | |
  | `bne` | | | | | F | D | X | M | W |
  | *thrown away* | | | | | | F | | | |
  | `lw`, next time round | | | | | | | F | D | X |

- Bracket from the first `lw` to the second: `6 ticks`.

## 11. Multiplying and dividing (1:10)

**Narration**

Adding fits in one tick. Multiplying doesn't.

Think of multiplying on paper. You write one row for each digit, then add up the rows. In
binary every row is easy: it's either the number itself, shifted along, or zero. But there are
thirty-two rows, plus two more to handle negative numbers, and adding them takes time.

The slow part of any addition is the carry, travelling from one end to the other. So the
multiplier puts it off. It squeezes three rows into two, over and over, without letting any
carry travel. After eight rounds only two rows are left, and it does one ordinary addition. The
whole thing takes three ticks: one to collect the two numbers, one to squeeze the rows, and one
for the final addition.

Division is long division, the way you learned it in school, one binary digit at a time. It
takes thirty-three ticks, and everything behind it waits. Programs divide far less often than
they add, so that's a reasonable trade for a small circuit.

**Picture**

- Paper multiplication of `1011 × 1101`, four shifted rows and the result `10001111`.
- 34 thin rows collapsing: `34 → 23 → 16 → 11 → 8 → 6 → 4 → 3 → 2`. A flip-flop line, then one
  final adder.
- Long division with a tick counter running to 33.

## 12. Living with real memory (1:00)

**Narration**

The memory has habits of its own, and the pipeline is built around them.

It doesn't answer at once. You give it an address at one tick, and the data comes out during the
next. So the fetch stage always works one step ahead: while one instruction is arriving, it's
already asking for the next. Loads and stores do the same. They send their address from the
execute stage, so that the data arrives just as they reach the memory stage.

It can also do only one thing at a time. If a program loads a number from the instruction memory,
fetching has to pause for a tick to let it through.

And it stores thirty-two bits side by side, which is four letters of text. To change just one
letter, there are four separate write switches, one for each byte. The other three letters stay as
they are.

**Picture**

- Two-column timing: `tick 1: address →`, `tick 2: → data`. Overlay it on the pipeline, with the
  address leaving Execute and the data arriving in Memory.
- One door, two visitors: fetch steps aside for one tick while a load goes through.
- A row of four boxes `H E L P`; only the last write switch is on; it becomes `H E L L`.

## 13. Talking to the outside world (1:15)

**Narration**

The serial port sends text over a single wire, one bit after another. There's no clock on that
wire, so both sides have to agree on the speed beforehand. Ours holds each bit for four hundred and
thirty-four ticks. A low start bit announces a letter, eight bits follow, and a high stop bit ends
it. The receiver waits for the start, then looks at the wire in the middle of each bit, where it's
most likely to be steady. Sixteen received letters can wait in line until the program reads them.

The timer counts microseconds. A program can store a time in it, and be alerted when that time
comes.

The sixteen pins can each be an input or an output. Inputs have a hidden danger. A button doesn't
know about our clock, so it can change at the very instant a flip-flop takes its snapshot. The
flip-flop can then hang between zero and one for a moment. So every signal from outside passes
through two flip-flops in a row, which gives it a whole tick to make up its mind.

**Picture**

- The letter `H` leaving as a waveform: `start`, `0 0 0 1 0 0 1 0`, `stop`. Receiver marks fall in
  the middle of each bit. Counter: `434 ticks per bit`.
- A timer and an alarm time beside it; they become equal; a bell rings.
- A flip-flop as a ball balanced on a hill between `0` and `1`; it rolls down before the second
  flip-flop takes its picture.

## 14. Interruptions, mistakes and waking up (1:35)

**Narration**

Sometimes the normal order has to be broken. The timer runs out. A letter arrives. Or a program does
something impossible.

In each case the processor stops at a clean point between two instructions, writes down where it was
and what happened, and jumps to a piece of code written for the occasion. Afterwards, that code can
send it back to where it left off.

"A clean point" is the hard part, because five instructions are in progress. Everything before the
interruption must finish. Everything after it must leave no trace, even if it was already halfway
through. So a problem doesn't act immediately. It's attached to its instruction like a red tag, and
travels with it to the last stage. Meanwhile, no instruction behind a red tag is allowed to write to
memory.

One question is left: what runs first? When a chip is switched on, its memory holds random garbage.
So one small program is built out of gates, and can't be lost. It sends the letter R, for ready, over
the serial port, and waits. A computer at the other end sends the real program in pieces, each with a
checksum, a number calculated from its contents. The chip repeats the calculation. If it matches, it
answers K. If not, it answers E, and the piece is sent again. When everything has arrived, it jumps to
the new program.

**Picture**

- The loop running; a bell rings; a bookmark drops between two instructions; the view jumps to a block
  labelled `handler`, then returns to the bookmark.
- Pipeline with a red tag on the instruction in Execute. Those ahead complete; a store behind it
  reaches Execute and finds its gate to memory closed.
- Memory full of flickering random digits, with one small solid block: `boot program`.
- Conversation between a laptop and the chip. Chip: `R`. Laptop: a parcel labelled `address | length |
  data | checksum`. Chip: `K`. A second parcel is damaged; chip: `E`; it's sent again; chip: `K`.

# Part 4: Writing the hardware: RTL

## 15. Hardware as text (1:00)

**Narration**

Nobody draws twenty thousand gates by hand. The design is written as text, in a language called
SystemVerilog. The style is known as RTL, for register transfer level. You describe what the registers
hold, and what happens to the values on their way from one register to the next.

Here's a complete example. It's the small counter from the first milestone. On every rising edge of
the clock: if reset is active, set the count to zero. Otherwise, if counting is enabled, the count
becomes itself plus one.

It looks like a program, but it isn't one. Nothing runs it from top to bottom. It describes a circuit
that exists all at once: sixteen flip-flops to hold the count, an adder that always computes the next
value, and a clock that decides when to store it. If I write two such blocks, I don't get two steps. I
get two circuits, working side by side.

**Picture**

- The real code, from `asic/smoke/counter.sv`:

  ```systemverilog
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) count_o <= '0;
    else if (en_i) count_o <= count_o + 1'b1;
  end
  ```

- Each line lights up the piece of circuit it describes: the reset line, the enable, the adder, and
  sixteen flip-flops feeding back into the adder.
- Two copies of the block appear side by side and tick together.

## 16. Building the processor in blocks (1:00)

**Narration**

The processor and the system around it are twenty-two files like that, about two thousand one hundred
lines in all. Each block has one job and a clear border. One does the arithmetic. One decodes
instructions. One holds the registers. One decides whether a branch is taken. Then there are the
multiplier, the divider, the fetch unit and the devices. The largest, called core, contains the
pipeline itself and connects the others.

Keeping the borders strict pays off in several places. The memory is described in just one file. For
simulation it's a simple model. For the chip, that one file is swapped for another with the factory's
memory blocks inside, and nothing else has to change.

The decoder shows another habit: failing safely. If it doesn't recognise an instruction, it switches
off every control signal except one, "illegal". So even garbage can't change a register or a memory
cell by accident.

**Picture**

- A tree of files growing into blocks. `core.sv` in the middle; `alu`, `decoder`, `regfile`, `branch`,
  `mul`, `div`, `csr` and `fetch` around it; then `memory`, `uart`, `clint`, `gpio` and `boot_rom` in
  `soc.sv`.
- The memory file is lifted out and replaced by one with eight real memory blocks inside; the wires
  around it stay put.
- An unknown bit pattern enters the decoder; a panel of about twenty indicator lights goes dark except
  `illegal`.

## 17. Reading a real piece of it (1:10)

**Narration**

Let's read the most important few lines in the pipeline. This is forwarding, the shortcut from
earlier.

Here's what it says. If the instruction one stage ahead is going to write a register, and it's the same
register I'm about to read, take its result. Otherwise, if the instruction two stages ahead is going to
write that register, take that one. Otherwise, use the value I already have.

The order matters. If both are about to write the same register, the nearer one is newer, so it has to
win. Swap those two lines and the processor would still pass a lot of tests. It would simply be wrong
now and then.

And there's a special case around it. In RISC-V, register zero always reads as zero, even if an
instruction claims to write to it. So a value for register zero must never be forwarded.

That's what this work is like. Each rule takes a line or two. The effort goes into finding every case
where a rule is needed.

**Picture**

- The real code from `rtl/core/core.sv`, with stage names coloured to match the pipeline:

  ```systemverilog
  if (id_ex_q.instr[19:15] != '0) begin
    if (ex_mem_q.rd_we && ex_mem_q.instr[11:7] == id_ex_q.instr[19:15])
      rs1_ex = ex_mem_q.result;
    else if (mem_wb_q.rd_we && mem_wb_q.instr[11:7] == id_ex_q.instr[19:15])
      rs1_ex = mem_wb_q.data;
  end
  ```

- Each phrase of the narration highlights its part of the code and the matching wire in the pipeline.
- Two instructions ahead both write `t1`, with values `5` and `9`; the nearer one, `9`, wins.

# Part 5: Testing

## 18. Running a chip that doesn't exist (1:15)

**Narration**

A bug in software can be fixed with an update. A bug in a finished chip can't. So a large part of this
project is testing, and there are more lines of tests than of processor.

First the text itself is checked by a tool that looks for suspicious things, such as a wire with the
wrong width. Then another tool turns the hardware description into an ordinary program that behaves
exactly like the circuit, tick by tick. Now we can run the processor before it exists.

Each block is tested alone first. The arithmetic unit gets two thousand pairs of numbers for each of its
ten operations, including awkward ones like the largest negative number, and every answer is compared with
one calculated separately. The divider is made to divide by zero. The serial port gets damaged letters.

Then the blocks are put together, and the memories are filled with random values, as they would be on a
real chip. A program is sent in through the serial pins, one bit at a time. And back come the words: hello
world.

**Picture**

- `text → check → simulation program → waveforms`, with the waveforms ticking.
- Seventeen small test benches, one per block, turning green one after the other.
- The awkward numbers: `0`, `1`, `-1`, `2147483647`, `-2147483648`.
- Terminal: `R`, `K`, `K`, … then `hello world`.

## 19. Official tests (1:00)

**Narration**

Next come tests that other people wrote. That matters, because if I misunderstand the standard, my own
tests will contain the same misunderstanding.

RISC-V has a public set of small programs, each aimed at one instruction. All one hundred and twenty-seven
runs that apply to this design pass. Then there are the architecture certification tests, which compare the
results with an official reference model. All one hundred and five that were selected pass.

But it's worth asking what a number like that means. Fourteen of the hundred and five turn out to check
nothing here, because every case in them is about features we left out. So the honest number is
ninety-one. The project's own notes say so, by name.

There's also a set of fifty-six cases for mistakes: every kind of error, with stores placed right behind it
in the pipeline, to check that none of them slips through to memory.

**Picture**

- Wall of 127 tiles turning green, then 105 dots.
- 14 of the 105 dots fade: `91 that test this design`.
- The red tag from scene 14 with stores one, two, three and four places behind; each one is stopped at the
  gate to memory.

## 20. Ten million random instructions (1:10)

**Narration**

Written tests have a weakness. They only cover what somebody thought of. A pipeline fails on combinations: a
load, then a branch, then a store, with a wait at just the wrong moment.

So we generate programs at random. They're deliberately nasty. They use only a few registers, so nearly
every instruction depends on a recent one. They jump about, they rewrite their own instructions, and they
cause errors on purpose. Interruptions arrive at random times.

To know the right answers, we use Spike, a trusted software model of a RISC-V processor. We run each program
on both, and compare them after every single instruction. In the longest run, that was two hundred and
sixty-eight programs and ten million instructions. There were no differences.

And how do we know that random programs reach the difficult cases? We count. There's a list of seventy-two
situations, such as "a loaded number used by the very next instruction, as an address". Each one has to occur
at least ten times, or the test fails.

**Picture**

- Dice turning into lines of code.
- Two columns scrolling in step, `our processor` and `Spike`, a check mark on every line and a counter
  stopping at `10,041,336`. `differences: 0`.
- A grid of 72 cells filling with counts; the last one passes 10: `72 of 72`.

## 21. Breaking it on purpose (1:30)

**Narration**

One doubt remains. Maybe the tests find nothing because they aren't looking in the right place. So we broke the
processor on purpose. Remove one forwarding wire. Skip one wait. Get one sign wrong. Each time, all the tests
run, and somebody has to notice.

The first time, two of these planted bugs got through. One was a load followed directly by a jump back to the
top of a loop. The random programs had never tried it. Now they do.

In a later round, forty-nine bugs were planted and forty-six were caught. Two of the missed ones turned out
to be harmless: the processor would lose a little time but never give a wrong answer. The third was more
embarrassing. A test for interruptions had been written in a way that could never fail. It was green, and it
meant nothing. It's fixed now, and it catches the bug.
Today there are fifty planted bugs on the list, and the tests catch every one.

In none of these cases was the real design wrong. But if it had been, we wouldn't have known. That's the reason
to test the tests.

But all of these tests use examples, even if there are millions of them. One last check doesn't. A tool treats the
processor as a mathematical formula, and searches every possible program, value and interruption for one that breaks a
rule. There are sixty-two rules, and it found nothing. It does have limits. For most rules, it only looks at the first
fourteen ticks after starting. And the arithmetic inside multiplication and division is left to the other tests.

All of this runs automatically. Every change to the design triggers the checks, with a million random
instructions. Every night there are ten million more, always with new programs.

**Picture**

- The pipeline. Scissors cut the forwarding wire; a red alarm: `caught`.
- Another cut, and silence: `missed`. The missing case is added to the random programs; replay: `caught`.
- Scoreboard: `49 planted`, `46 caught`, `2 harmless`, `1 bad test, fixed`. Then: `today: 50 of 50`.
- A test with its light painted green on the glass; peel it off.
- A wide field of dots, a few of them lit: `examples`. Then the whole field lights up: `every program, for the first few ticks`.
  `62 rules, 0 broken`. Below, dimmer: `most rules: 14 ticks`, `not inside × and ÷`.
- A calendar: every change, every night.

## 22. How fast is it? (0:30)

**Narration**

Two standard programs measure speed. On these, our processor needs about one point three ticks for each
instruction. The ideal would be one. The rest is waiting for loads, wrong guesses, and multiplications.

At fifty million ticks a second, that's nearly forty million instructions every second. One of the two programs,
Dhrystone, is scored against a VAX-11/780, a computer from 1977 the size of a few wardrobes. Ours comes out about
sixty-six times faster.

**Picture**

- A bar of `1.3` ticks split into `1.0 work` and `0.3 waiting`.
- `50 million ÷ 1.3 ≈ 38 million instructions per second`.
- The VAX cabinets beside a chip a few millimetres wide: `× 66`.

# Part 6: From text to silicon

## 23. Synthesis: from text to gates (1:00)

**Narration**

Now the text has to become something a factory can make. The first step is called synthesis. A program reads the
description, works out what logic it needs, and builds it from a catalogue of ready-made parts. The factory's
catalogue has eighty-four of them, called standard cells: gates, flip-flops and buffers, each already drawn down
to the last transistor.

Our counter becomes sixty cells. Sixteen are the flip-flops that hold the count. The other forty-four work out the
next value.

The processor becomes about twenty-two thousand cells. Around two thousand four hundred are flip-flops. That's a
third of a square millimetre of cells. The tool also adds up the delays along each path from flip-flop to flip-flop.
At this point the answer looks comfortable, with more than eight nanoseconds to spare. But there are no wires yet, so
it's too good to be true. Keep that in mind.

**Picture**

- The three lines of counter code dissolve into 60 cells: `16 flip-flops + 44 gates`.
- Zoom out to the processor: `22,025 cells`, `0.33 mm²`.
- The 20 ns ruler with a green path and `8 ns to spare*`. The asterisk: `*without wires`.

## 24. The floor plan (0:55)

**Narration**

Next we decide where the big things go. This is the floor plan, and it's drawn by people, not by the tool.

The planned chip is four point three millimetres wide and two point four high. Most of what you see is memory. There
are sixteen blocks, in two rows of eight. Instructions are on the left, data on the right. Each block's connections
are on one edge, and those edges all face the middle. Between the rows is a channel four tenths of a millimetre high.
The whole processor and all its devices go in there.

Around the outside is a ring of thirty-six pads, where thin wires will connect the chip to its package. Only twenty
of them carry signals: the clock, reset, two for the serial port, and sixteen pins. The other sixteen are for power.

**Picture**

- Empty rectangle `4.3 × 2.4 mm`. Sixteen memory blocks slide into two rows, flipped so their connection edges face the
  middle channel, `0.4 mm`.
- Colour the left eight `instructions` and the right eight `data`.
- Pads fill in around the edge, nine per side: `20 signals`, `16 power`.
- Label throughout: `planned layout, not final`.

## 25. Power (0:55)

**Narration**

Power gets its own scene, because Ohm's law applies here too. The supply is only one point two volts. Every wire has
resistance, so when current flows, some of that voltage is lost on the way. If too much is lost, the gates at the far
end get slower, and a path that just fitted into twenty nanoseconds no longer does.

The answer is plenty of thick metal. The chip has seven layers of metal wiring. The lower five are thin, with wires a
fifth of a thousandth of a millimetre wide. The top two are roughly ten times wider, so they have far less resistance.
Power comes in from the pads to a ring around the core, crosses the chip on the thick upper layers, and drops down
to the rows of cells. Over the memories there's an extra set of straps.

**Picture**

- `V = I × R` beside a long thin wire: `1.2 V` at one end, a little less at the other.
- Cross-section of the metal stack: `Metal1` to `Metal5` thin, `TopMetal1` and `TopMetal2` thick, joined by vertical
  connections.
- Power spreading from the pads into the ring, along the straps, down into the rows.

## 26. Placement and the clock tree (1:20)

**Narration**

Now every cell needs a position. All cells have the same height, so they line up in rows, like books on shelves.

The tool starts roughly. It treats connections like springs, which pull connected cells together, while another force
keeps them from piling up. When that settles, every cell is moved to an exact place on a shelf. We don't fill the shelves.
In the chip plan, only about a third of the space is used, because the wires will need room too.

Then comes the clock. Every flip-flop must take its snapshot at the same moment, but they're spread out, and one wire
can't drive thousands of them. So the tool builds a tree. One buffer drives several others, and each of those drives a
small group of flip-flops, with every branch about equally long. Our counter needs five buffers for sixteen flip-flops.
The processor needs more than three hundred.

Being too fast is a problem as well. If a value races from one flip-flop to the next before that one has finished its
snapshot, it spoils the picture. A slower clock doesn't help. So the tool puts small delays into paths that are too
quick. In the counter, there are twenty-eight of them.

**Picture**

- Cells as coloured dots, springs contracting, then snapping to rows.
- A tree growing from one point: trunk, branches, groups of flip-flops, all flashing together.
- Two flip-flops with a very short wire: the new value arrives while the shutter is still open and blurs the photo. A small
  delay is inserted; the photo is sharp.

## 27. Routing (1:30)

**Narration**

The cells are placed, but they aren't connected. Routing draws the wires.

Think of a city with several levels of roads. On one level, all roads run north to south. On the next, east to west. To turn
a corner, a wire moves to another level through a tiny vertical connection, called a via. Because each level has one
direction, thousands of wires can cross without touching.

It happens in two passes. First comes a rough plan: which wire goes through which neighbourhood, so that no area gets
overcrowded. Then the detailed router draws every wire exactly, on a fine grid, following the factory's rules. How
wide must a wire be? How far apart must two wires be? How much metal must surround a via?

It doesn't get it right the first time. For our counter, the first attempt broke seventeen rules. It tore out the
offending wires and tried again: four. And again: none. The result is about three millimetres of wire and six hundred and
sixteen vias, in a square less than a sixth of a millimetre wide.

Once, it got stuck. An early version of the counter had a signal connection right beside the clock's. Clock wires get
extra spacing, so there was no legal solution, and the router went on trying forever. The fix was to move the connections
further apart.

**Picture**

- Street levels: `Metal2` north–south, `Metal3` east–west, and so on, with lifts for vias.
- A coarse map with crowded districts in orange, then the exact wires on top.
- Router attempts on the real counter: `17 → 4 → 0`, violations flashing red and disappearing.
- The finished counter: [images/counter-layout.png](images/counter-layout.png). The red horizontal lines are signal wires;
  the pale vertical pairs carry power.
- The clock pin with its wide safety zone and a neighbour standing inside it; slide the neighbour away.

## 28. When the wires are real (2:00)

**Narration**

With wires in place, the comfortable timing from before is gone. A wire has resistance, and it has capacitance to
everything around it. Before a voltage can change at the far end, that capacitance has to be charged through that
resistance. So long wires are slow.

A tool now measures this for every wire in the drawing, and all the paths are added up again. That's done three times.
Once for a cold chip with a high voltage, when everything is fast. Once for normal conditions. And once for a chip at a
hundred and twenty-five degrees with a low voltage, when everything is slow. The design has to work in all three.

A trial layout with realistic wires is where this project got its biggest surprise. The multiplier took two ticks then, and
it was eight point six nanoseconds too late. That isn't a small miss, when you only have twenty.

The first idea was to split it into four smaller multipliers. That hardly helped, because each of them still ended in its own
travelling carry. What worked was cutting just before the final addition, with a row of flip-flops in between. That's why it
takes three ticks today.

The next problem was addresses. A load worked out its address in the general arithmetic unit, and then checked that the address
was valid, and only then asked the memory. Now it has a small adder of its own, and it asks at once, while the check runs
alongside. If the address is bad, the memory ignores the request. That made it quicker without costing a single tick.

This is the loop at the centre of chip design. You draw it, measure it, go back and change the text, and then test everything
again.

**Picture**

- A wire drawn as a chain of small resistors, each with a capacitor to ground. A step enters on the left and arrives late and
  rounded on the right.
- Three gauges: `−40 °C, 1.32 V: fast`, `25 °C, 1.20 V: typical`, `125 °C, 1.08 V: slow`.
- The ruler: a red bar `8.6 ns` past the end. Four smaller bars that still stick out. Then one clean cut, and both pieces fit.
- Before: `calculate → check → ask` in a row. After: `calculate`, then `ask` and `check` side by side.
- A circle: `RTL → layout → timing → RTL`, with `test` on the arrow back to layout.

## 29. The final checks (1:25)

**Narration**

Before a layout may go to a factory, it has to pass a set of checks called sign-off.

Can it be made? Two independent programs go through every shape in the drawing and compare it with the factory's rules.

Is it still the same circuit? Another program looks only at the drawing. It finds every transistor and every wire, and works out
what circuit they form. That's compared with the gates we started from. If one wire went to the wrong place, this finds it.

Will it survive being made? During manufacture, a long piece of metal can collect electric charge, like an antenna, and break
through the delicate transistor it's connected to. So long wires are interrupted, or given a safe path for the charge.

And does the timing hold, in all three conditions, with not too much load on any gate?

One lesson was built into our own checks. The tools can skip a step and mention it only as a warning. So our script treats a
missing result as a failure. A check that didn't run must never look like one that passed.

The counter goes through all of this, seventy-seven steps from text to drawing, and passes. That now happens automatically for
every change, so we know the path itself still works.

**Picture**

- Three questions with a check mark each: `can it be made?`, `is it the same circuit?`, `will it survive?`. Then `is it fast
  enough?`.
- Drawing → extracted transistors → circuit, laid over the original; a match.
- A long wire collecting charge like a lightning rod; it's broken by a jump to a higher layer.
- The real report scrolling: `ok  Routing DRC 0`, `ok  LVS 0`, `ok  Antenna 0`, … `SIGN-OFF PASSED`. One line reads `not run` and
  turns red.

## 30. The processor's own layout (1:25)

**Narration**

So what does all this give for the real processor? This is a trial layout: the processor by itself, without its memories
and pads.

It's a square, eight tenths of a millimetre wide, with about twenty-five thousand cells in it. Here are the registers.
This is the pipeline and its arithmetic. This part handles interruptions, and keeps the counters. And this is multiplication
and division, the biggest group of all. Nobody told the tool where to put them. It only tried to keep the wires short, and
the cells that work together ended up together.

The clock reaches all of it through three hundred and twenty-eight buffers. And more than two thousand small delays hold back
the values that would arrive too early.

Then come the wires. The first try broke more than thirteen thousand rules. The second and third still broke eight thousand.
The fourth broke a hundred and thirty-eight, and the fifth, none. One point three metres of wire, and a hundred and
seventy-eight thousand vias, on a chip smaller than a grain of rice.

And is it fast enough? This time, the delays come from the real wires, with an allowance for the memories. In a cold chip, there are
almost seven nanoseconds to spare. In a normal one, almost six. And in the worst case, a hot chip on a low voltage, a little over half
a nanosecond. That's not much, but it's enough: every value arrives before the next tick.

**Picture**

- The real layout, drawn from the finished run. Outline first, then every cell in grey.
- Registers, pipeline, interruptions and multiplication light up one by one, each in its colour.
- The clock tree in orange, then the delays in yellow.
- All the wires. Beside them a bar chart of broken rules after each try: `13,595`, `8,575`, `8,348`, `138`, `0`.
- One tick as a ruler, with a bar for each condition: `6.8`, `5.8` and `0.56 ns to spare`.

# Part 7: Your turn

## 31. Building it yourself (1:25)

**Narration**

Everything you've seen is in the project's repository, and you can repeat all of it on an ordinary computer
running Linux.

One script installs every tool, at exactly the versions used here. One command runs the tests. Another compiles
a C program and runs it on the processor. Two more turn the processor into gates, and take the counter all the
way to a finished layout.

But if you want to understand it, build your own, in the same order. Start with the counter, and take it all the way to a
layout. Then write the small blocks: the arithmetic unit, the registers, the decoder. Test each one alone before you go on.
Connect them into a processor that does everything in one step, and get the official tests to pass.

Only then cut it into five stages. Add forwarding, then the waits, then the guessing. Compare it with Spike from the first
day, because that's what will find your mistakes. Then add interruptions, multiplication and the devices. And plant
some bugs, to see whether your tests are any good.

At each step, you have something that works, and a test that proves it. That's the real method here, and it's worth more
than any single trick in the design.

**Picture**

- Terminal, one command per sentence: `tools/setup.sh`, `make lint test`, `make run-hello`, `make synth`, `make gds-smoke`.
- A staircase of ten steps, each with its test beside it: `counter → layout`, `blocks → unit tests`, `one-step processor →
  riscv-tests`, `five stages → Spike`, `forwarding, waits, guessing → random programs`, `interruptions → trap tests`,
  `multiply and divide → rv32um`, `devices and boot → hello world`, `planted bugs → all caught`, `layout → sign-off`.

## 32. What was done, and what's left (1:15)

**Narration**

Let's put the whole journey in order.

First came the specification, and a counter that proved the tools. Then a simple processor that did everything in one step. Then the
pipeline, compared with a trusted model almost from the start. Interruptions, multiplication and division followed. Then the memories and
devices around it, the boot program, and the moment it said hello world. Then the speed tests, the certification tests, ten
million random instructions and the mathematical check. And then the layout, which sent us back to improve the design.

What's left? A deeper run of the mathematical check, further from the start. The layout of the full chip, with its memories and pads,
through all the final checks. And one more simulation, this time of the finished gates instead of the text. After that, it's ready to go
to a factory.

Look back at what it's made of. Switches make gates. Gates add. Flip-flops remember, and a clock keeps them in step. Instructions tell them
what to do, and a pipeline keeps every part busy. There's no point where it suddenly turns into a computer. It's switches all the way up.

**Picture**

- The milestone ladder from scene 4, lighting up rung by rung as each is named. Rungs 3 and 8 stay half lit.
- Checklist: `deeper mathematical check: open`, `full chip layout: open`, `simulation of the finished gates: open`.
- Pull back from a single switch, through the adder and the pipeline, to the whole floor plan. End on the terminal: `hello world`.

## Facts and sources

Check these again before recording. **Will change** marks figures that depend on work still going on.

| Scene | Claim | Source |
| --- | --- | --- |
| 1, 16 | About 2,000 lines; 22 files | 2,136 lines in `rtl/core` (13 files) and `rtl/soc` (9), comments and boot ROM included |
| 2 | NAND is four transistors | `sg13g2_nand2_1` in the IHP kit |
| 4 | 16 against 256 memory blocks; 9 ns; 50 MHz | Decisions 2 and 3 in `docs/decisions.md` |
| 5 | 57 instructions | `docs/SPEC.md`, Instruction set |
| 9, 10 | Penalties of 0, 1 and 2 ticks | `docs/SPEC.md`, Microarchitecture |
| 10 | The loop takes 6 ticks | Simulated at commit 722ba2f: lists of 100 and 1,100 numbers differ by 6,000 cycles |
| 11 | 34 rows, 8 rounds; 3 and 33 ticks | `rtl/core/mul.sv`, `rtl/core/div.sv` |
| 13 | 434 ticks per bit, 16 letters | `rtl/soc/uart.sv` |
| 18 | More lines of tests than of processor | About 5,000 lines in `tb/` and `tests/`, configuration files left out |
| 18 | 17 blocks; 2,000 pairs per operation | `tb/unit/test_units.py`, `tb/unit/test_alu.py` |
| 19 | 127, 56, 105 and 14 | `docs/results.md`, M4 and M5 |
| 20 | 268 programs, 10,041,336 instructions; 72 cases | `docs/results.md`, M3 |
| 21 | 49 planted, 46 caught; today 50 of 50 | `docs/results.md`, M2, M4 and "Repeated on the final chip RTL" |
| 21 | Formal: 62 of 62 checks; depth 14 cycles for most, 20 and 28 for the rest; multiplier and divider replaced by stand-ins | `docs/results.md`, `tests/formal/README.md`. **Will change** when the depth-20 run ends |
| 21 | Every change, every night | `.github/workflows/`. Nightly also runs the certification tests |
| 22 | About 1.3 ticks per instruction | 1.31 on both CoreMark and Dhrystone, `docs/results.md`, M7 |
| 22 | 66 times a VAX-11/780 | 1.33 DMIPS/MHz × 50 MHz; that machine defines 1 DMIPS. `docs/results.md`, M7 |
| 23 | 84 cells in the catalogue | IHP kit, `sg13g2_stdcell` |
| 23, 26, 27, 29 | Counter: 60 cells, 5 clock buffers, 28 delays, 17 → 4 → 0, 3.12 mm of wire, 616 vias, 77 steps | `make gds-smoke`, run for this script at commit 722ba2f |
| 23 | Processor: 22,025 cells, 2,418 flip-flops, 0.333 mm², 8.25 ns to spare | `make synth` at commit 722ba2f. Includes the simulation-only trace registers, which the chip leaves out. **Will change** |
| 24, 25 | Floor plan, pads, power | `asic/chip/` on the layout branch, not merged. **Will change** |
| 25 | Wire widths of 0.2 µm, and 1.64 and 2 µm | IHP kit, `sg13g2_tech.lef` (minimum widths) |
| 27 | The router that never finished | `docs/decisions.md`, Flow notes |
| 28 | 8.6 ns; the four-part multiplier; the address adder | Decisions 20 and 21 |
| 26 | Processor: 328 clock buffers | Trial layout of the core alone at commit 722ba2f, with `asic/core_layout/` from the same branch. **Will change** |
| 30 | 0.80 × 0.82 mm, 25,638 cells, 328 clock buffers, 2,075 delays; broken rules 13,595, 8,575, 8,348, 138, 0; 1.35 m of wire, 178,107 vias; 6.82, 5.85 and 0.56 ns to spare; no hold violations | Trial run of `asic/core_layout`, at commit 722ba2f, after extraction. All checks in `asic/check_signoff.py` pass. Broken rules are from the first routing run, before antenna repair. The paths to spare include input and output allowances for the memories. **Will change** |
| 31 | Commands | `README.md`; `Makefile`; Ubuntu 24.04 |
| 32 | Three things open | Milestones M3 and M8 in `docs/SPEC.md`. **Will change** |

**Simplified on purpose**

- Scene 2: the design tools may pick a faster adder than the simple chain.
- Scene 6: a load from the *instruction* memory makes fetch wait one tick (scene 12 says so).
- Scene 7: the one-step version left out multiplication, division and interruptions.
- Scenes 7 and 28: loads, stores and some jumps now use the separate address adder.
- Scene 28: the order of the fixes is right, but the address path was a tight spot, not a miss of a known size.
