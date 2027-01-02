// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The RTL behind exercises/align.wave.json: the read, compute and write path of module 3, small.
// The memory holds 50 + k at address k. It answers after two clocks, and one register follows.
module align (
    input  logic       clk,
    input  logic       rst,
    input  logic       rd_en,
    input  logic [2:0] rd_addr,
    output logic [6:0] wr_data,
    output logic       wr_en,
    output logic [2:0] wr_addr
);
  logic [6:0]      ram, ram_reg;
  logic [3:1]      en_d;
  logic [3:1][2:0] addr_d;

  always_ff @(posedge clk) begin
    ram     <= 7'd50 + 7'(rd_addr);
    ram_reg <= ram;
    wr_data <= ram_reg;
    addr_d  <= {addr_d[2:1], rd_addr};
    en_d    <= rst ? '0 : {en_d[2:1], rd_en};
  end

  assign wr_en   = en_d[3];
  assign wr_addr = addr_d[3];
endmodule
