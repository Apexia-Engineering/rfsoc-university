// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// capture_pkg: the words that every block of a capture chain agrees on. Given.
// A packed struct is one vector. The first field is at the top, the last at bit 0.

package capture_pkg;

  parameter int SAMPLE_W = 16;
  parameter int COUNT_W  = 10;

  typedef enum logic [1:0] {RX_A, RX_B, RX_C, RX_D} channel_t;

  // One sample and what we know about it: 20 bits.
  typedef struct packed {
    logic                       last;       // bit 19: the final sample of a burst
    logic                       overrange;  // bit 18: the converter ran out of range
    channel_t                   channel;    // bits 17:16
    logic signed [SAMPLE_W-1:0] sample;     // bits 15:0
  } beat_t;

  // What we want to know about a whole burst: 29 bits.
  typedef struct packed {
    channel_t            channel;    // bits 28:27
    logic                overrange;  // bit 26: any sample of the burst was out of range
    logic [COUNT_W-1:0]  count;      // bits 25:16: samples in the burst
    logic [SAMPLE_W-1:0] peak;       // bits 15:0: the largest size of a sample, unsigned
  } stats_t;

  // The size of a signed sample. -32768 gives 32768, which fits because the result is unsigned.
  function automatic logic [SAMPLE_W-1:0] size_of(input logic signed [SAMPLE_W-1:0] s);
    size_of = (s < 0) ? SAMPLE_W'(-s) : SAMPLE_W'(s);
  endfunction

endpackage
