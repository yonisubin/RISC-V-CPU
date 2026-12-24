// Minimal ELF32 little-endian RISC-V loader.
#pragma once
#include <elf.h>

#include <cstdint>
#include <cstring>
#include <fstream>
#include <functional>
#include <iterator>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

struct ElfImage {
  uint32_t entry = 0;
  std::map<uint32_t, uint8_t> bytes;        // load address -> value
  std::map<std::string, uint32_t> symbols;  // e.g. "tohost"
};

inline ElfImage load_elf(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) throw std::runtime_error("cannot open " + path);
  const std::vector<char> f((std::istreambuf_iterator<char>(in)), {});

  auto read = [&](uint64_t off, void* dst, size_t n) {
    if (off + n > f.size()) throw std::runtime_error("truncated ELF: " + path);
    std::memcpy(dst, f.data() + off, n);
  };

  Elf32_Ehdr eh;
  read(0, &eh, sizeof eh);
  if (std::memcmp(eh.e_ident, ELFMAG, SELFMAG) || eh.e_ident[EI_CLASS] != ELFCLASS32 ||
      eh.e_ident[EI_DATA] != ELFDATA2LSB || eh.e_machine != EM_RISCV)
    throw std::runtime_error("not a 32-bit little-endian RISC-V ELF: " + path);

  ElfImage img;
  img.entry = eh.e_entry;
  for (int i = 0; i < eh.e_phnum; i++) {
    Elf32_Phdr ph;
    read(eh.e_phoff + uint64_t(i) * eh.e_phentsize, &ph, sizeof ph);
    if (ph.p_type != PT_LOAD) continue;
    std::vector<uint8_t> seg(ph.p_filesz);
    read(ph.p_offset, seg.data(), seg.size());
    // Only file contents are loaded. Zeroing .bss is the program's job, as on
    // the chip, so a missing clear shows up in simulation.
    for (size_t b = 0; b < seg.size(); b++) img.bytes[ph.p_paddr + uint32_t(b)] = seg[b];
  }

  for (int i = 0; i < eh.e_shnum; i++) {
    Elf32_Shdr sh, str;
    read(eh.e_shoff + uint64_t(i) * eh.e_shentsize, &sh, sizeof sh);
    if (sh.sh_type != SHT_SYMTAB) continue;
    read(eh.e_shoff + uint64_t(sh.sh_link) * eh.e_shentsize, &str, sizeof str);
    for (uint32_t s = 0; s < sh.sh_size / sizeof(Elf32_Sym); s++) {
      Elf32_Sym sym;
      read(sh.sh_offset + uint64_t(s) * sizeof sym, &sym, sizeof sym);
      std::string name;
      for (uint64_t p = uint64_t(str.sh_offset) + sym.st_name; p < f.size() && f[p]; p++)
        name += f[p];
      if (!name.empty()) img.symbols[name] = sym.st_value;
    }
  }
  return img;
}
