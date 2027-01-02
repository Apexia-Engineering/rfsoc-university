// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// adder_tree: adds N signed numbers, one new set per clock, with a register after every adder.
//
// The specification:
//   - N is a power of two, 2 or more. Any other N stops the simulation with a message.
//   - x holds the inputs side by side: x[0] is the lowest W bits
//   - sum is exact: W + log2(N) bits, so it can never overflow
//   - sum and out_valid come log2(N) clocks after x and in_valid
//
// The nodes are numbered like a tournament. The N inputs are nodes N to 2N-1. Node k adds nodes
// 2k and 2k+1, so node 1 holds the total:
//
//                node 1            level 2, the output
//              /        \
//          node 2      node 3      level 1
//          /    \      /    \
//         n4    n5    n6    n7     the inputs, for N = 4

module adder_tree #(
    parameter int N = 8,
    parameter int W = 12,
    localparam int L = $clog2(N)
) (
    input  logic                  clk,
    input  logic                  rst,       // clears the valid bits only
    input  logic                  in_valid,
    input  logic [N-1:0][W-1:0]   x,
    output logic                  out_valid,
    output logic signed [W+L-1:0] sum
);

  // ------------------------------------------------ refuse an N that the tree cannot do
  if (N < 2 || (N & (N - 1)) != 0) begin : g_check
    $error("adder_tree: N must be a power of two, 2 or more");  // stops Yosys, and Verilator when it lints
  end

`ifndef SYNTHESIS
  initial if (N < 2 || (N & (N - 1)) != 0) $fatal(1, "adder_tree: N is %0d, not a power of two", N);
`endif

  // ------------------------------------------------ the tree
  logic signed [W+L-1:0] node [1:2*N-1];  // wires only: give each node its own register

  for (genvar i = 0; i < N; i++) begin : g_leaf
    assign node[N+i] = (W + L)'($signed(x[i]));
  end

  for (genvar k = 1; k < N; k++) begin : g_node
    logic signed [W+L-1:0] total;
    always_ff @(posedge clk) total <= node[2*k] + node[2*k+1];
    assign node[k] = total;
  end

  assign sum = node[1];

  // ------------------------------------------------ valid travels beside the data
  logic [L-1:0] valid_q;

  // {valid_q, in_valid} has L + 1 bits. The cast keeps the low L, which shifts by one place and
  // drops the oldest. Written as {valid_q[L-2:0], in_valid} it would not compile for L = 1.
  always_ff @(posedge clk) begin
    if (rst) valid_q <= '0;
    else valid_q <= L'({valid_q, in_valid});
  end

  assign out_valid = valid_q[L-1];

endmodule
