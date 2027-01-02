// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// dac_player: plays words 0 to `last` of a RAM, over and over, without a seam.
// RFSoC University, 120 module 12 (your turn).
//
//   enable      1: play. 0: finish the loop that is running, then send zeros
//   last        index of the last word, so the loop is last + 1 words long. Read at each loop start
//   loop_start  one clock, together with word 0 on the output: trigger a capture with it
//
// The RF-DAC takes a word on every clock once its TREADY is high, and it does not
// look at TVALID. So "no data" has to mean zeros on TDATA, and the word after the
// last one has to be word 0, on the very next clock.
//
// Plain Verilog-2001: a Vivado block design takes it as a module reference.

`default_nettype none

module dac_player #(
  parameter integer WIDTH        = 32,
  parameter integer ADDR_WIDTH   = 14,
  parameter integer READ_LATENCY = 2     // clocks from ram_addr to ram_data, 2 with the output register
) (
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF m_axis, ASSOCIATED_RESET aresetn" *)
  input  wire                  aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire                  aresetn,

  input  wire                  enable,
  input  wire [ADDR_WIDTH-1:0] last,
  output wire                  playing,
  output reg                   loop_start,

  output wire                  ram_en,
  output wire [ADDR_WIDTH-1:0] ram_addr,
  input  wire [WIDTH-1:0]      ram_data,

  output reg  [WIDTH-1:0]      m_axis_tdata,
  output wire                  m_axis_tvalid,
  input  wire                  m_axis_tready
);

  reg                    run;
  reg [ADDR_WIDTH-1:0]   addr, last_q;
  reg [READ_LATENCY-1:0] data_here;      // run, delayed until the word it asked for arrives
  reg [READ_LATENCY-1:0] first_here;

  wire unused = data_here[READ_LATENCY-1] & first_here[READ_LATENCY-1];   // delete when TODO 2 and 3 use them

  assign playing       = run;
  assign ram_en        = 1'b1;           // keeps the RAM's output register moving
  assign ram_addr      = addr;
  assign m_axis_tvalid = 1'b1;           // there is always a word, if only a zero

  always @(posedge aclk) begin
    if (~run) begin
      addr   <= {ADDR_WIDTH{1'b0}};
      last_q <= last;
      run    <= enable & m_axis_tready;  // low only until the DAC tile has started
    end else if (addr == last_q) begin
      run    <= 1'b0;                    // TODO 1: this loop has a seam. Where, and how long is it?
    end else begin
      addr   <= addr + 1'b1;
    end

    data_here    <= {data_here[READ_LATENCY-2:0], run};
    first_here   <= {first_here[READ_LATENCY-2:0], run & (addr == {ADDR_WIDTH{1'b0}})};
    m_axis_tdata <= ram_data;            // TODO 2: what does the DAC play when nothing should play?
    loop_start   <= run & (addr == {ADDR_WIDTH{1'b0}});  // TODO 3: word 0 is not on the output yet

    if (~aresetn) begin
      run          <= 1'b0;
      data_here    <= {READ_LATENCY{1'b0}};
      first_here   <= {READ_LATENCY{1'b0}};
      m_axis_tdata <= {WIDTH{1'b0}};
      loop_start   <= 1'b0;
    end
  end

endmodule

`default_nettype wire
