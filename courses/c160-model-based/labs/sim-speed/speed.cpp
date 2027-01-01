// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The same as tb_speed.v, for Verilator. Prints the checksum.
#include "Vfir_core.h"
#include "verilated.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>

int main(int, char **argv) {
  auto *dut = new Vfir_core;
  std::uint32_t total = 0;
  std::uint16_t x = 0;
  dut->clk = 0; dut->reset = 1; dut->clk_enable = 1; dut->validIn = 1; dut->x = 0; dut->eval();
  dut->reset = 0; dut->eval();
  for (long n = std::atol(argv[1]); n > 0; n--) {
    dut->clk = 1; dut->eval();
    dut->clk = 0; dut->eval();
    total += static_cast<std::uint32_t>(static_cast<std::int32_t>(static_cast<std::int16_t>(dut->y)));
    x = static_cast<std::uint16_t>(x + 12345);
    dut->x = x;
  }
  std::printf("%d\n", static_cast<std::int32_t>(total));
}
