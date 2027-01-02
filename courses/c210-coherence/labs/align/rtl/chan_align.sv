// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Alignment stage for N_CH channels: each one gets a whole-sample shift of 0 to 15 and a 16-tap
// complex FIR (labs/frac-delay/rtl/cfir).
//
//   load with load_ch, load_addr, load_re, load_im   one tap of one channel, into its standby bank
//   load_shift with load_ch and shift                the channel's standby shift
//   commit                                           every channel switches to its standby values
//
// All channels share in_valid, so their samples stay in step. Channel 0 is in the low bits.
// After a commit that changes a shift, ignore the next 32 output samples: they mix old and new.
module chan_align #(
    parameter int N_CH = 4
) (
    input  logic                      clk,
    input  logic                      rst,
    input  logic                      load,
    input  logic                      load_shift,
    input  logic        [        3:0] load_ch,
    input  logic        [        7:0] load_addr,
    input  logic signed [       17:0] load_re,
    input  logic signed [       17:0] load_im,
    input  logic        [        3:0] shift,
    input  logic                      commit,
    input  logic                      in_valid,
    input  logic        [16*N_CH-1:0] in_re,
    input  logic        [16*N_CH-1:0] in_im,
    output logic                      out_valid,
    output logic        [16*N_CH-1:0] out_re,
    output logic        [16*N_CH-1:0] out_im
);

  logic [N_CH-1:0] valids;
  assign out_valid = valids[0];

  for (genvar i = 0; i < N_CH; i++) begin : g_ch
    logic mine, valid;
    logic [3:0] standby, active;
    logic [31:0] history[16];
    logic [31:0] picked, newest;

    assign mine   = load_ch == 4'(i);
    assign newest = {in_im[16*i+:16], in_re[16*i+:16]};

    always_ff @(posedge clk) begin
      if (load_shift && mine) standby <= shift;
      if (commit) active <= standby;

      if (in_valid) begin
        history[0] <= newest;
        for (int k = 1; k < 16; k++) history[k] <= history[k-1];
        picked <= active == 4'd0 ? newest : history[active-4'd1];
      end
      valid <= in_valid;

      if (rst) begin
        valid   <= 1'b0;
        standby <= '0;
        active  <= '0;
        for (int k = 0; k < 16; k++) history[k] <= '0;
      end
    end

    cfir u_fir (
        .clk,
        .rst,
        .load     (load && mine),
        .load_addr,
        .load_re,
        .load_im,
        .commit,
        .in_valid (valid),
        .in_re    (picked[15:0]),
        .in_im    (picked[31:16]),
        .out_valid(valids[i]),
        .out_re   (out_re[16*i+:16]),
        .out_im   (out_im[16*i+:16])
    );
  end

endmodule
