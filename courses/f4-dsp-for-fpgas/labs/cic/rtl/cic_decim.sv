// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// cic_decim: N integrators at the input rate, N combs at the output rate, and no
// multiplier. RFSoC University, F4 module 4.
//
// Two jobs:
//   1. Write the comb section. Each comb outputs its input minus the input it had
//      at the previous output sample. Right now the samples pass straight through.
//   2. Choose ACC_W. Each integrator adds up 2**R_LOG2 samples, and there are N of
//      them in a row. This value is enough for one.
module cic_decim #(
    parameter int IN_W   = 16,
    parameter int R_LOG2 = 4,                      // decimate by 2**R_LOG2
    parameter int N      = 4                       // stages
) (
    input  logic                                 clk,
    input  logic                                 rst,
    input  logic signed [IN_W-1:0]               x,        // one sample every clock
    output logic signed [IN_W+N*R_LOG2-1:0]      y,
    output logic                                 y_valid   // one clock in every 2**R_LOG2
);
  localparam int OUT_W = IN_W + N * R_LOG2;
  localparam int ACC_W = IN_W + R_LOG2;            // your number

  logic signed [ACC_W-1:0] integ [0:N-1];          // run at the input rate
  logic signed [ACC_W-1:0] c [0:N];                // c[0] samples the last integrator
  logic signed [ACC_W-1:0] z [0:N-1];              // what each comb saw last time
  logic [R_LOG2-1:0] count;
  logic strobe;

  assign strobe = &count;

  always_ff @(posedge clk) begin
    if (rst) begin
      count   <= '0;
      y_valid <= 1'b0;
      for (int k = 0; k < N; k++) begin
        integ[k] <= '0;
        z[k]     <= '0;
        c[k]     <= '0;
      end
      c[N] <= '0;
    end else begin
      count   <= count + 1'b1;
      y_valid <= strobe;

      // Integrators: these overflow all the time, and that is fine.
      for (int k = 0; k < N; k++)
        integ[k] <= integ[k] + ((k == 0) ? ACC_W'(x) : integ[k-1]);

      // Combs: one step for every output sample.
      if (strobe) begin
        c[0] <= integ[N-1];
        for (int k = 0; k < N; k++) begin
          z[k]   <= c[k];
          c[k+1] <= c[k];                          // your comb
        end
      end
    end
  end

  assign y = OUT_W'(c[N]);
endmodule
