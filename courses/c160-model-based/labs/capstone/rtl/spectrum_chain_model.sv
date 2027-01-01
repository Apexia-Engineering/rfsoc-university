// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Simulation stand-in for the chain generated from matlab/spectrum_chain.m: window, FFT, power.
// Not synthesizable. It has the ports HDL Coder would give the generated module, and it behaves
// like the FFT from DSP HDL Toolbox where that matters to the logic around it:
//
//   - no start-of-frame input: it counts valid samples from reset, N to a frame;
//   - a full frame comes out by itself, LATENCY clocks later, with no more input needed (checked on
//     a real one: test_the_last_frame_needs_no_push in ../../generated-hdl);
//   - outputs are in bit-reversed order, which is that FFT's default.
//
// The arithmetic is the golden model's, so the whole instrument can be tested bit for bit.
// The generated chain rounds in other places: compare.py says how close it has to be.

`default_nettype none

module spectrum_chain #(
  parameter int N       = 64,
  parameter int LATENCY = N / 2 + 9                   // from a frame's last input; any number works
) (
  input  wire logic               clk,
  input  wire logic               reset,
  input  wire logic               clk_enable,
  input  wire logic signed [15:0] dataIn_re,
  input  wire logic signed [15:0] dataIn_im,
  input  wire logic               validIn,
  output logic                    ce_out,
  output logic [47:0]             pwrOut,
  output logic                    startOut,
  output logic                    validOut
);

  localparam int  AW     = $clog2(N);
  localparam int  DEPTH  = 8;                          // frames that can be waiting at once
  localparam real TWO_PI = 6.283185307179586476925;

  assign ce_out = clk_enable;

  longint re [0:N-1];
  longint im [0:N-1];
  longint p [0:DEPTH*N-1];
  longint due [0:DEPTH-1];                             // the clock each finished frame may leave at
  longint now;
  int     fill, wr_frame, rd_frame, rd_index;

  function automatic longint even(input longint v, input int shift);    // round half to even
    longint half;
    half = 64'd1 <<< (shift - 1);
    even = (v + half) >>> shift;
    if (((v + half) & ((half <<< 1) - 1)) == 0) even = even & ~64'sd1;
  endfunction

  function automatic longint table16(input real x);                     // x times 65536, to nearest
    table16 = (x >= 0.0) ? $rtoi(65536.0 * x + 0.5) : -$rtoi(-65536.0 * x + 0.5);
  endfunction

  function automatic longint hann(input int n);
    hann = table16(0.5 - 0.5 * $cos(TWO_PI * n / N));
    if (hann > 65535) hann = 65535;
  endfunction

  // One frame: radix-2 decimation in frequency, halved and rounded at every stage, results left
  // in bit-reversed order, then the power of each.
  task automatic transform(input int slot);
    longint ar, ai, br, bi, wr, wi;
    for (int block = N; block >= 2; block = block / 2)
      for (int k = 0; k < block / 2; k++) begin
        wr = table16($cos(TWO_PI * k / block));
        wi = table16(-$sin(TWO_PI * k / block));
        for (int base = k; base < N; base = base + block) begin
          ar = re[base];
          ai = im[base];
          br = re[base + block / 2];
          bi = im[base + block / 2];
          re[base]             = even(ar + br, 1);
          im[base]             = even(ai + bi, 1);
          re[base + block / 2] = even((ar - br) * wr - (ai - bi) * wi, 17);
          im[base + block / 2] = even((ar - br) * wi + (ai - bi) * wr, 17);
        end
      end
    for (int k = 0; k < N; k++)
      p[slot * N + k] = re[k] * re[k] + im[k] * im[k];
  endtask

  always @(posedge clk or posedge reset)
    if (reset) begin
      fill     <= 0;
      wr_frame <= 0;
      rd_frame <= 0;
      rd_index <= 0;
      now      <= 0;
      validOut <= 1'b0;
      startOut <= 1'b0;
      pwrOut   <= '0;
    end else if (clk_enable) begin
      now <= now + 1;
      if (validIn) begin
        re[fill] = even(longint'(dataIn_re) * hann(fill), 9);
        im[fill] = even(longint'(dataIn_im) * hann(fill), 9);
        if (fill == N - 1) begin
          transform(wr_frame % DEPTH);
          due[wr_frame % DEPTH] <= now + longint'(LATENCY);
          wr_frame              <= wr_frame + 1;
          fill                  <= 0;
        end else fill <= fill + 1;
      end
      validOut <= 1'b0;
      startOut <= 1'b0;
      if (rd_frame != wr_frame && now >= due[rd_frame % DEPTH]) begin
        validOut <= 1'b1;
        startOut <= (rd_index == 0);
        pwrOut   <= 48'(p[(rd_frame % DEPTH) * N + rd_index]);
        if (rd_index == N - 1) begin
          rd_index <= 0;
          rd_frame <= rd_frame + 1;
        end else rd_index <= rd_index + 1;
      end
    end

  logic unused;
  assign unused = (AW > 0);

endmodule

`default_nettype wire
