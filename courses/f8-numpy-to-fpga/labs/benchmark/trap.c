// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A benchmark that measures nothing. The filter's output is never used, so the
// compiler is allowed to remove the filter.
//   gcc -O3 trap.c -o trap && ./trap             the output is thrown away
//   gcc -O3 -DUSE_IT trap.c -o trap && ./trap    the output is summed and printed
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define N (1 << 14)
static int16_t x[N], h[31];

static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec + 1e-9 * t.tv_nsec;
}

int main(void) {
  for (int i = 0; i < N; i++) x[i] = (int16_t)(i * 7919);
  for (int k = 0; k < 31; k++) h[k] = (int16_t)(100 * (k + 1));
  double best = 1e9;
  int64_t sink = 0;
  for (int rep = 0; rep < 2000; rep++) {
    double t0 = now();
    for (int i = 30; i < N; i++) {
      int64_t acc = 0;
      for (int k = 0; k < 31; k++) acc += (int32_t)h[k] * x[i - k];
#ifdef USE_IT
      sink += acc;
#endif
    }
    double t = now() - t0;
    if (t < best) best = t;
  }
  printf("%d samples in %.3g us: %.4g MSPS (sink %lld)\n", N, best * 1e6, N / best / 1e6, (long long)sink);
  return 0;
}
