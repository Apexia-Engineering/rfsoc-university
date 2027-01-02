// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Stands between the test bench and the kernel, as the code does that Vitis HLS puts there for
// co-simulation. The test bench calls energy() and gets this function.
//   COSIM_PHASE=capture   save the inputs, call the C++ kernel, return its result
//   COSIM_PHASE=check     ignore the C++ kernel, return what the RTL simulation wrote
// Without COSIM_PHASE it is plain C simulation.
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "energy.h"

energy_t energy_cpp(const sample_t i_in[N], const sample_t q_in[N]);  // energy.cpp, renamed

energy_t energy(const sample_t i_in[N], const sample_t q_in[N]) {
  const char* phase = std::getenv("COSIM_PHASE");
  if (phase && !std::strcmp(phase, "capture")) {
    static std::FILE* f = std::fopen("inputs.hex", "w");
    for (int n = 0; n < N; n++) std::fprintf(f, "%04x%04x\n", unsigned(ap_uint<16>(q_in[n])), unsigned(ap_uint<16>(i_in[n])));
    std::fflush(f);
  }
  if (phase && !std::strcmp(phase, "check")) {
    static std::FILE* f = std::fopen("outputs.txt", "r");
    unsigned long long value = 0;
    int latency, interval;
    if (!f || std::fscanf(f, "%llu %d %d", &value, &latency, &interval) != 3) {
      std::fprintf(stderr, "the RTL made fewer results than the test bench asks for\n");
      std::exit(5);
    }
    return value;
  }
  return energy_cpp(i_in, q_in);
}
