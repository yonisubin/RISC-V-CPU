// Simulator entry point: fills the memories with random data, loads an ELF and
// runs it until it writes to `tohost` or runs out of cycles. With --stop-on-trap
// it also ends at the first trap; the reference core cannot take traps and always
// stops there. Nonzero words written to `sim_console`, if the program has that
// symbol, are printed as characters.
//
// Exit codes: 0 program passed, 1 program reported failure, 2 bad usage or
// input, 3 unexpected trap, 4 timeout.
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <random>

#include "Vtb_top.h"
#include "Vtb_top___024root.h"
#include "elf_loader.h"
#include "verilated.h"

// Path to the RAM arrays, which differs between the two tb_top versions.
#ifdef REFERENCE_CORE
#define RAM(name) rootp->tb_top__DOT__##name##__DOT__mem
#else
#define RAM(name) rootp->tb_top__DOT__u_mem__DOT__##name##__DOT__mem
#endif
#if VM_TRACE
#include "verilated_vcd_c.h"
#endif

namespace {

constexpr uint32_t kImemBase = 0x00000000, kDmemBase = 0x10000000, kMemBytes = 64 * 1024;

class Sim {
 public:
  Sim(uint32_t seed, const char* vcd) : top_(new Vtb_top(&ctx_)) {
#if VM_TRACE
    if (vcd) {
      ctx_.traceEverOn(true);
      top_->trace(&trace_, 99);
      trace_.open(vcd);
      tracing_ = true;
    }
#else
    if (vcd) fprintf(stderr, "warning: built without tracing, ignoring --vcd\n");
#endif
    std::mt19937 rng(seed);
    for (uint32_t a = 0; a < kMemBytes / 4; a++) {
      imem()[a] = rng();
      dmem()[a] = rng();
    }
    top_->rst_ni = 0;
    tick();
    tick();
    top_->rst_ni = 1;
    settle();
  }

  // The shadow memory is changed only by retired stores. Comparing it with the
  // real RAMs exposes a store that should not have happened, or went missing.
  void start_shadow() {
    shadow_.assign(imem(), imem() + kMemBytes / 4);
    shadow_.insert(shadow_.end(), dmem(), dmem() + kMemBytes / 4);
  }

  void shadow_store(uint32_t addr, uint32_t be, uint32_t data) {
    uint32_t mask = 0;
    for (int i = 0; i < 4; i++)
      if (be >> i & 1) mask |= 0xffu << (8 * i);
    uint32_t& w = shadow_[(addr >= kDmemBase ? kMemBytes / 4 : 0) + ((addr & (kMemBytes - 1)) >> 2)];
    w = (w & ~mask) | (data & mask);
  }

  bool memory_matches_shadow(const char* elf) {
    for (uint32_t i = 0; i < 2 * kMemBytes / 4; i++) {
      const bool d = i >= kMemBytes / 4;
      const uint32_t idx = d ? i - kMemBytes / 4 : i, got = (d ? dmem() : imem())[idx];
      if (got == shadow_[i]) continue;
      printf("FAIL    %s: memory at 0x%08x is 0x%08x, retired stores give 0x%08x\n", elf,
             (d ? kDmemBase : kImemBase) + 4 * idx, got, shadow_[i]);
      return false;
    }
    return true;
  }

  // Outputs for the current cycle, sampled before the next rising edge.
  const Vtb_top& out() const { return *top_; }

  // Applies to the current cycle, so call this before looking at out().
  void drive(bool mmio_wait, uint32_t irq) {
    if (top_->mmio_wait_i == mmio_wait && top_->irq_i == irq) return;
    top_->mmio_wait_i = mmio_wait;
    top_->irq_i = irq;
    top_->eval();
  }

  void tick() {
    top_->clk_i = 1;
    step();
    settle();
  }

  // Re-evaluate with the clock low, e.g. after memory has been changed.
  void settle() {
    top_->clk_i = 0;
    step();
  }

  ~Sim() {
#if VM_TRACE
    if (tracing_) trace_.close();
#endif
    top_->final();
  }

  void poke(uint32_t addr, uint8_t v) {
    const uint32_t shift = 8 * (addr & 3), idx = (addr & (kMemBytes - 1)) >> 2;
    IData* w;
    if (addr - kImemBase < kMemBytes) w = &imem()[idx];
    else if (addr - kDmemBase < kMemBytes) w = &dmem()[idx];
    else throw std::runtime_error("ELF loads outside RAM at " + hex(addr));
    *w = (*w & ~(0xffu << shift)) | (uint32_t(v) << shift);
  }

 private:
  static std::string hex(uint32_t v) {
    char b[11];
    snprintf(b, sizeof b, "0x%08x", v);
    return b;
  }
  IData* imem() { return &top_->RAM(u_imem)[0]; }
  IData* dmem() { return &top_->RAM(u_dmem)[0]; }

  void step() {
    top_->eval();
#if VM_TRACE
    if (tracing_) trace_.dump(ctx_.time());
#endif
    ctx_.timeInc(10);
  }

  std::vector<uint32_t> shadow_;
  VerilatedContext ctx_;
  std::unique_ptr<Vtb_top> top_;
#if VM_TRACE
  VerilatedVcdC trace_;
  bool tracing_ = false;
#endif
};

// One line per retired instruction, in the format of Spike's --log-commits.
void log_retire(FILE* f, const Vtb_top& o) {
  fprintf(f, "core   0: 3 0x%08x (0x%08x)", o.retire_pc_o, o.retire_instr_o);
  const unsigned rd = (o.retire_instr_o >> 7) & 31;
  if (o.retire_rd_we_o && rd) fprintf(f, " x%-2u 0x%08x", rd, o.retire_rd_data_o);
  if (o.retire_mem_req_o) {
    fprintf(f, " mem 0x%08x", o.retire_mem_addr_o);
    if (o.retire_mem_we_o) {
      const int bytes = __builtin_popcount(o.retire_mem_be_o);
      const uint32_t v = o.retire_mem_wdata_o & (0xffffffffu >> (32 - 8 * bytes));
      fprintf(f, " 0x%0*x", 2 * bytes, v);
    }
  }
  fputc('\n', f);
}

}  // namespace

int main(int argc, char** argv) {
  const char *elf = nullptr, *vcd = nullptr, *log = nullptr;
  uint32_t seed = 1;
  uint64_t max_cycles = 1000000;
  bool usage = false, mmio_wait = false, irqs = false;
#ifdef REFERENCE_CORE
  bool stop_on_trap = true;
#else
  bool stop_on_trap = false;
#endif
  for (int i = 1; i < argc; i++) {
    const std::string a = argv[i];
    const bool has_value = i + 1 < argc;
    if (a == "--vcd" && has_value) vcd = argv[++i];
    else if (a == "--log" && has_value) log = argv[++i];
    else if (a == "--seed" && has_value) seed = strtoul(argv[++i], nullptr, 0);
    else if (a == "--max-cycles" && has_value) max_cycles = strtoull(argv[++i], nullptr, 0);
    else if (a == "--stop-on-trap") stop_on_trap = true;
    else if (a == "--mmio-wait") mmio_wait = true;
    else if (a == "--irqs") irqs = true;
    else if (a[0] != '-' && !elf) elf = argv[i];
    else usage = true;
  }
  if (!elf || usage) {
    fprintf(stderr,
            "usage: %s [--seed N] [--max-cycles N] [--log FILE] [--vcd FILE] [--stop-on-trap]\n"
            "       [--mmio-wait] [--irqs] program.elf\n"
            "  --mmio-wait  random wait states on peripheral accesses\n"
            "  --irqs       interrupts at random times, each held until it is taken\n",
            argv[0]);
    return 2;
  }

  try {
    const ElfImage img = load_elf(elf);
    if (img.entry != 0) throw std::runtime_error("program must start at address 0");
    const auto sym = img.symbols.find("tohost");
    if (sym == img.symbols.end()) throw std::runtime_error("program has no `tohost` symbol");
    const uint32_t tohost = sym->second;
    const auto con = img.symbols.find("sim_console");
    const bool has_console = con != img.symbols.end();
    const uint32_t console = has_console ? con->second : 0;

    Sim sim(seed, vcd);
    for (auto [addr, v] : img.bytes) sim.poke(addr, v);
    sim.settle();
    sim.start_shadow();

    std::unique_ptr<FILE, int (*)(FILE*)> logf(log ? fopen(log, "w") : nullptr, fclose);
    if (log && !logf) throw std::runtime_error(std::string("cannot write ") + log);

    uint64_t retired = 0;
    std::mt19937 rng(seed + 1);
    uint32_t irq = 0, long_wait = 0;
    for (uint64_t cycle = 1; cycle <= max_cycles; cycle++, sim.tick()) {
      const Vtb_top& o = sim.out();
      if (irqs && rng() % 64 == 0) irq |= 1u << rng() % 3;
      // Mostly short waits; now and then one that outlasts a divide
      if (mmio_wait && long_wait) long_wait--;
      else if (mmio_wait && rng() % 256 == 0) long_wait = 40;
      if (mmio_wait || irqs) sim.drive(mmio_wait && (long_wait || rng() % 2), irq);
      // mcause 3, 7 and 11 are bits 0, 1 and 2 of irq_i
      if (o.trap_o && o.trap_irq_o) irq &= ~(1u << o.trap_cause_o / 4);
      if (o.trap_o) {
        if (o.retire_o || o.retire_rd_we_o || o.retire_mem_we_o) {
          printf("FAIL    %s: trapping instruction at pc 0x%08x changes state\n", elf,
                 o.retire_pc_o);
          return 1;
        }
        if (!stop_on_trap) continue;
        const uint32_t cause = o.trap_cause_o, pc = o.retire_pc_o, instr = o.retire_instr_o;
        for (int i = 0; i < 5; i++) sim.tick();  // let any stray store land
        if (!sim.memory_matches_shadow(elf)) return 1;
        printf("TRAP    %s: cause %u at pc 0x%08x, instruction 0x%08x\n", elf, cause, pc, instr);
        return 3;
      }
      if (!o.retire_o) continue;
      retired++;
      if (logf) log_retire(logf.get(), o);
      if (o.retire_mem_we_o && (o.retire_mem_addr_o & ~kDmemBase) < kMemBytes)
        sim.shadow_store(o.retire_mem_addr_o, o.retire_mem_be_o, o.retire_mem_wdata_o);
      if (has_console && o.retire_mem_we_o && o.retire_mem_addr_o == console && o.retire_mem_wdata_o)
        putchar(o.retire_mem_wdata_o & 0xff);
      if (o.retire_mem_we_o && o.retire_mem_addr_o == tohost && o.retire_mem_wdata_o) {
        // riscv-tests convention: 1 is a pass, otherwise (test number << 1) | 1
        const uint32_t v = o.retire_mem_wdata_o;
        sim.tick();  // the single-cycle core writes at the coming edge
        if (!sim.memory_matches_shadow(elf)) return 1;
        if (v == 1) printf("PASS    %s", elf);
        else printf("FAIL    %s: test %u", elf, v >> 1);
        printf(" (%llu instructions, %llu cycles, CPI %.3f)\n", (unsigned long long)retired,
               (unsigned long long)cycle, double(cycle) / double(retired));
        return v == 1 ? 0 : 1;
      }
    }
    printf("TIMEOUT %s: pc 0x%08x after %llu cycles\n", elf, sim.out().retire_pc_o,
           (unsigned long long)max_cycles);
    return 4;
  } catch (const std::exception& e) {
    fprintf(stderr, "error: %s\n", e.what());
    return 2;
  }
}
