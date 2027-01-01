// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The front door with a converter that misses clocks.
//   tb_take wait gap_at gap_length rail_at
// The converter is silent for `wait` clocks, then sends 1, 2, 3 ... but nothing for gap_length clocks
// before sample gap_at, and a full-scale value at sample rail_at (-1: never). Samples are counted from
// the first one of the run, after the stale ones. Prints seen, the first and last sample, and the count.
#include <cstdio>
#include <cstdlib>

#include "take.h"

struct converter {
  long wait, gap_at, gap, rail_at, next;
  bool read_nb(sample_t& v) {
    if (wait > 0) { wait--; return false; }
    const long n = next - STALE;
    if (n == gap_at && gap > 0) { gap--; return false; }
    v = value(n);
    next++;
    return true;
  }
  sample_t read() { const sample_t v = value(next - STALE); next++; return v; }
  sample_t value(long n) const {
    sample_t v;
    v.range() = ap_int<16>(n == rail_at ? 32764 : n % 20000 + 1);
    return v;
  }
};

int main(int argc, char** argv) {
  if (argc != 5) return 2;
  const long gap_at = std::atol(argv[2]), rail_at = std::atol(argv[4]);
  converter i = {std::atol(argv[1]), gap_at, std::atol(argv[3]), rail_at, 0}, q = {0, -1, 0, -1, 0};
  hls::stream<iq_t> out("out");
  ap_uint<2> seen;
  take(i, q, out, 1, seen);
  long count = 0, wrong = 0;
  ap_int<16> first = 0, last = 0;
  while (!out.empty()) {
    const iq_t x = out.read();
    last = x.i.range();
    if (count == 0) first = last;
    if (x.i != i.value(count) || x.q != q.value(count)) wrong++;
    count++;
  }
  std::printf("%d %d %d %d %ld %ld\n", int(seen[SEEN_OVERFLOW]), int(seen[SEEN_GAP]), int(first), int(last), count, wrong);
  return 0;
}
