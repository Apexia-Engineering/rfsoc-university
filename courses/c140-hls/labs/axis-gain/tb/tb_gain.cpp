// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for gain. Four packets go through, and a model of a receiving DMA takes them.
// Like AMD's AXI DMA, it ends a transfer at the beat that carries TLAST. It also throws away
// beats whose TKEEP is 0, as AMD's stream width converter does.
#include <cmath>
#include <cstdio>

#include "gain.h"

static int clamp16(long long v) { return v > 32767 ? 32767 : v < -32768 ? -32768 : int(v); }

// Take one packet of at most `room` samples. Returns the samples stored, or -1 if the
// stream ran dry and the DMA would still be waiting for TLAST.
static int dma_receive(hls::stream<beat_t>& s, int room, int* i_out, int* q_out, int& beats) {
  int stored = 0;
  beats = 0;
  while (!s.empty()) {
    beat_t b = s.read();
    beats++;
    if (b.keep == 0xF && stored < room) {
      i_out[stored] = sample_t(b.data.range(15, 0));
      q_out[stored] = sample_t(b.data.range(31, 16));
      stored++;
    }
    if (b.last) return stored;
  }
  return -1;
}

static int packet(const char* name, int n, int g, double amplitude) {
  hls::stream<beat_t> in("in"), out("out");
  static int want_i[4096], want_q[4096], got_i[4096], got_q[4096];
  for (int k = 0; k < n; k++) {
    int i = int(std::lround(32767 * amplitude * std::cos(0.1 * k)));
    int q = int(std::lround(32767 * amplitude * std::sin(0.1 * k)));
    beat_t b;
    b.data.range(15, 0) = i;
    b.data.range(31, 16) = q;
    b.keep = -1;
    b.strb = -1;
    b.last = k == n - 1;
    in.write(b);
    want_i[k] = clamp16(((long long)i * g + 8192) >> 14);
    want_q[k] = clamp16(((long long)q * g + 8192) >> 14);
  }
  gain(in, out, g);
  int beats;
  int stored = dma_receive(out, 4096, got_i, got_q, beats);
  std::printf("%-16s %4d beats out, ", name, beats);
  if (stored < 0) {
    std::printf("no TLAST: the DMA is still waiting\n");
    return 1;
  }
  int wrong = 0;
  for (int k = 0; k < stored && k < n; k++) wrong += got_i[k] != want_i[k] || got_q[k] != want_q[k];
  std::printf("%4d samples in memory, %d of them wrong\n", stored, wrong);
  return wrong != 0 || stored != n;
}

int main() {
  int failures = 0;
  failures += packet("gain 1", 1024, 16384, 0.9);
  failures += packet("gain 0.5", 256, 8192, 0.9);
  failures += packet("gain 1.9, clips", 1024, 31130, 0.9);
  failures += packet("one beat", 1, 16384, 0.5);
  std::printf("%d of 4 packets failed\n", failures);
  return failures != 0;
}
