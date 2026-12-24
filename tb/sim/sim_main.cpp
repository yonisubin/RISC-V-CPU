// Simulator entry point: fills the memories with random data, loads an ELF,
// then reads every loaded byte back through the RAM ports.
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <random>

#include "Vtb_top.h"
#include "Vtb_top___024root.h"
#include "elf_loader.h"
#include "verilated.h"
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
    top_->eval();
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

  uint8_t read(uint32_t addr) {
    const bool d = addr >= kDmemBase;
    top_->imem_req_i = !d;
    top_->dmem_req_i = d;
    top_->imem_addr_i = top_->dmem_addr_i = (addr >> 2) & 0x3fff;
    tick();
    return (d ? top_->dmem_rdata_o : top_->imem_rdata_o) >> (8 * (addr & 3));
  }

 private:
  static std::string hex(uint32_t v) {
    char b[11];
    snprintf(b, sizeof b, "0x%08x", v);
    return b;
  }
  IData* imem() { return &top_->rootp->tb_top__DOT__u_imem__DOT__mem[0]; }
  IData* dmem() { return &top_->rootp->tb_top__DOT__u_dmem__DOT__mem[0]; }

  void tick() {
    for (int c = 0; c < 2; c++) {
      top_->clk_i = c;
      top_->eval();
#if VM_TRACE
      if (tracing_) trace_.dump(ctx_.time());
#endif
      ctx_.timeInc(10);
    }
  }

  VerilatedContext ctx_;
  std::unique_ptr<Vtb_top> top_;
#if VM_TRACE
  VerilatedVcdC trace_;
  bool tracing_ = false;
#endif
};

}  // namespace

int main(int argc, char** argv) {
  const char *elf = nullptr, *vcd = nullptr;
  uint32_t seed = 1;
  for (int i = 1; i < argc; i++) {
    const std::string a = argv[i];
    if (a == "--vcd" && i + 1 < argc) vcd = argv[++i];
    else if (a == "--seed" && i + 1 < argc) seed = strtoul(argv[++i], nullptr, 0);
    else if (a[0] != '-' && !elf) elf = argv[i];
    else elf = nullptr, i = argc;
  }
  if (!elf) {
    fprintf(stderr, "usage: %s [--seed N] [--vcd FILE] program.elf\n", argv[0]);
    return 2;
  }
  try {
    const ElfImage img = load_elf(elf);
    if (img.bytes.empty()) throw std::runtime_error("ELF has nothing to load");
    Sim sim(seed, vcd);
    for (auto [addr, v] : img.bytes) sim.poke(addr, v);
    size_t bad = 0;
    for (auto [addr, v] : img.bytes) bad += sim.read(addr) != v;
    printf("%s: entry 0x%08x, %zu bytes loaded, %zu mismatches\n", elf, img.entry,
           img.bytes.size(), bad);
    return bad ? 1 : 0;
  } catch (const std::exception& e) {
    fprintf(stderr, "error: %s\n", e.what());
    return 2;
  }
}
