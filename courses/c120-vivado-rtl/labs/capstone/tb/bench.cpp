// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A bench for analyzer_path, fast enough for 256 averages of 4096 points.
// It plays the RF-ADC (a sample on every clock, for ever) and the processor (AXI4-Lite).
//
//   bench SAMPLES AVG_LOG2 OUT RUNS [b]
//     SAMPLES   16-bit I and Q, interleaved, little-endian. Repeats when it runs out
//     OUT       the power window after the last run: 4096 64-bit words
//     RUNS      runs back to back
//     b         send the samples to ADC_B and pick it; ADC_A then gets a constant
//
// Prints one line of JSON: id, status, frames, peak_bin, clocks.

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

#include "Vanalyzer_path.h"
#include "verilated.h"

static Vanalyzer_path top;
static std::vector<uint16_t> samples;
static size_t next_sample = 0;
static uint64_t clocks = 0;
static bool use_b = false;

static void tick() {
  // Everything changes just after the rising edge, like outputs of registers on the same clock.
  top.aclk = 0;
  top.eval();
  top.aclk = 1;
  top.eval();
  const uint16_t i = samples[2 * next_sample], q = samples[2 * next_sample + 1];
  next_sample = (next_sample + 1) % (samples.size() / 2);
  top.a_i = use_b ? 0x1000 : i;
  top.a_q = use_b ? 0x1000 : q;
  top.b_i = use_b ? i : 0x1000;
  top.b_q = use_b ? q : 0x1000;
  ++clocks;
}

static void write32(uint16_t addr, uint32_t data) {
  top.s_axi_awaddr = addr;
  top.s_axi_wdata = data;
  top.s_axi_awvalid = top.s_axi_wvalid = 1;
  bool aw = false, w = false;
  while (!(aw && w)) {
    top.eval();
    const bool aw_now = top.s_axi_awvalid && top.s_axi_awready, w_now = top.s_axi_wvalid && top.s_axi_wready;
    tick();
    if (aw_now) { aw = true; top.s_axi_awvalid = 0; }
    if (w_now) { w = true; top.s_axi_wvalid = 0; }
  }
  while (!top.s_axi_bvalid) tick();
  tick();
}

static uint32_t read32(uint16_t addr) {
  top.s_axi_araddr = addr;
  top.s_axi_arvalid = 1;
  top.eval();
  while (!top.s_axi_arready) tick();
  tick();
  top.s_axi_arvalid = 0;
  while (!top.s_axi_rvalid) tick();
  const uint32_t data = top.s_axi_rdata;
  tick();
  return data;
}

int main(int argc, char** argv) {
  if (argc < 5) {
    std::fprintf(stderr, "usage: bench SAMPLES AVG_LOG2 OUT RUNS [b]\n");
    return 2;
  }
  use_b = argc > 5;
  std::FILE* f = std::fopen(argv[1], "rb");
  if (!f) { std::perror(argv[1]); return 2; }
  uint16_t pair[2];
  while (std::fread(pair, 2, 2, f) == 2) samples.insert(samples.end(), pair, pair + 2);
  std::fclose(f);
  const uint32_t k = std::strtoul(argv[2], nullptr, 0);
  const int runs = std::atoi(argv[4]);

  top.aresetn = 0;
  top.adc_valid = 1;
  top.pick_b = use_b;
  for (int n = 0; n < 8; ++n) tick();
  top.aresetn = 1;
  for (int n = 0; n < 8; ++n) tick();

  const uint32_t id = read32(0x00);
  write32(0x08, k);
  next_sample = 0;                       // so the run starts near the top of the file
  for (int r = 0; r < runs; ++r) {
    write32(0x04, 1);
    const uint64_t limit = clocks + (4096ull << k) + 20000;
    while (!top.irq) {
      tick();
      if (clocks > limit) { std::fprintf(stderr, "run %d never finished\n", r); return 1; }
    }
  }
  const uint32_t status = read32(0x0C), frames = read32(0x10), peak = read32(0x14);
  f = std::fopen(argv[3], "wb");
  if (!f) { std::perror(argv[3]); return 2; }
  for (int n = 0; n < 8192; ++n) {
    const uint32_t word = read32(static_cast<uint16_t>(0x1000 + 4 * n));
    std::fwrite(&word, 4, 1, f);
  }
  std::fclose(f);
  std::printf("{\"id\": %u, \"status\": %u, \"frames\": %u, \"peak_bin\": %u, \"clocks\": %llu}\n",
              id, status, frames, peak, static_cast<unsigned long long>(clocks));
  return 0;
}
