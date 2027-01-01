// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// FIR filter with complex samples and complex taps, and a second bank of taps to load in peace.
//
//   Load:    hold load = 1 with load_addr, load_re and load_im, one tap per clock. This fills the
//            standby bank; the filter keeps using the active one.
//   Switch:  commit = 1 for one clock copies the standby bank over the active bank, all taps at
//            once. Give every channel the same commit and they all change on the same sample.
//
// Samples Q1.15, taps Q2.16 (CF fraction bits). The output is rounded half up and clamped.
// Latency is 4 + log2(NT) clocks. NT must be a power of two.
module cfir #(
    parameter int NT = 16,
    parameter int DW = 16,
    parameter int CW = 18,
    parameter int CF = 16
) (
    input  logic                 clk,
    input  logic                 rst,
    input  logic                 load,
    input  logic        [   7:0] load_addr,
    input  logic signed [CW-1:0] load_re,
    input  logic signed [CW-1:0] load_im,
    input  logic                 commit,
    input  logic                 in_valid,
    input  logic signed [DW-1:0] in_re,
    input  logic signed [DW-1:0] in_im,
    output logic                 out_valid,
    output logic signed [DW-1:0] out_re,
    output logic signed [DW-1:0] out_im
);

  localparam int LEVELS = $clog2(2 * NT);
  localparam int AW = $clog2(NT);
  localparam int SW = DW + CW + LEVELS;
  localparam logic signed [SW-1:0] TOP = SW'((1 << (DW - 1)) - 1);
  localparam logic signed [SW-1:0] BOTTOM = -TOP - 1;
  localparam logic signed [SW-1:0] HALF = SW'(1 << (CF - 1));

  logic signed [CW-1:0] sb_re[NT], sb_im[NT], act_re[NT], act_im[NT];
  logic signed [DW-1:0] x_re[NT], x_im[NT];
  logic signed [SW-1:0] t_re[LEVELS+1][2*NT], t_im[LEVELS+1][2*NT];
  logic [LEVELS+1:0] valid;

  function automatic logic signed [DW-1:0] round_clamp(input logic signed [SW-1:0] s);
    logic signed [SW-1:0] r;
    r = (s + HALF) >>> CF;
    if (r > TOP) return TOP[DW-1:0];
    if (r < BOTTOM) return BOTTOM[DW-1:0];
    return r[DW-1:0];
  endfunction

  always_ff @(posedge clk) begin
    if (load) begin
      sb_re[load_addr[AW-1:0]] <= load_re;
      sb_im[load_addr[AW-1:0]] <= load_im;
    end
    if (commit)
      for (int k = 0; k < NT; k++) begin
        act_re[k] <= sb_re[k];
        act_im[k] <= sb_im[k];
      end
  end

  always_ff @(posedge clk) begin
    // the last NT samples
    if (in_valid) begin
      x_re[0] <= in_re;
      x_im[0] <= in_im;
      for (int k = 1; k < NT; k++) begin
        x_re[k] <= x_re[k-1];
        x_im[k] <= x_im[k-1];
      end
    end

    // four products per tap: (a + jb)(c + jd) = (ac - bd) + j(ad + bc)
    for (int k = 0; k < NT; k++) begin
      t_re[0][2*k]   <= SW'(x_re[k]) * SW'(act_re[k]);
      t_re[0][2*k+1] <= -(SW'(x_im[k]) * SW'(act_im[k]));
      t_im[0][2*k]   <= SW'(x_re[k]) * SW'(act_im[k]);
      t_im[0][2*k+1] <= SW'(x_im[k]) * SW'(act_re[k]);
    end

    // adder tree, one register per level
    for (int l = 1; l <= LEVELS; l++)
      for (int i = 0; i < 2 * NT / (1 << l); i++) begin
        t_re[l][i] <= t_re[l-1][2*i] + t_re[l-1][2*i+1];
        t_im[l][i] <= t_im[l-1][2*i] + t_im[l-1][2*i+1];
      end

    out_re    <= round_clamp(t_re[LEVELS][0]);
    out_im    <= round_clamp(t_im[LEVELS][0]);
    valid     <= {valid[LEVELS:0], in_valid};
    out_valid <= valid[LEVELS+1];

    if (rst) begin
      valid     <= '0;
      out_valid <= 1'b0;
      for (int k = 0; k < NT; k++) begin
        x_re[k] <= '0;
        x_im[k] <= '0;
      end
    end
  end

endmodule
