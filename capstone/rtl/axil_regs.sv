// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// AXI4-Lite slave: the register map of the capstone.
//
//   0x0000  ID        R    0x53504543, "SPEC"
//   0x0004  CTRL      W    bit 0 start (ignored while busy), bit 1 soft reset. Reads 0
//   0x0008  AVG_LOG2  RW   k, 0 to 16. A larger number is stored as 16
//   0x000C  STATUS    R    bit 0 busy, 1 done, 2 overflow seen, 3 gap seen
//   0x0010  FRAMES    R    frames averaged so far in this run
//   0x0014  PEAK_BIN  R    bin with the most power in the last finished run
//   0x1000  POWER     R    N x 64-bit averaged power, bin 0 first, low word first.
//                          Reads 0 unless done is 1
//
// One write and one read at a time. Every address answers OKAY: a bus error
// would stop a processor, and a register window has better ways to complain.

`default_nettype none

module axil_regs #(
  parameter int N = 4096
) (
  input  wire logic        clk,
  input  wire logic        aresetn,

  input  wire logic [15:0] s_axi_awaddr,
  input  wire logic [2:0]  s_axi_awprot,
  input  wire logic        s_axi_awvalid,
  output logic             s_axi_awready,
  input  wire logic [31:0] s_axi_wdata,
  input  wire logic [3:0]  s_axi_wstrb,
  input  wire logic        s_axi_wvalid,
  output logic             s_axi_wready,
  output logic [1:0]       s_axi_bresp,
  output logic             s_axi_bvalid,
  input  wire logic        s_axi_bready,
  input  wire logic [15:0] s_axi_araddr,
  input  wire logic [2:0]  s_axi_arprot,
  input  wire logic        s_axi_arvalid,
  output logic             s_axi_arready,
  output logic [31:0]      s_axi_rdata,
  output logic [1:0]       s_axi_rresp,
  output logic             s_axi_rvalid,
  input  wire logic        s_axi_rready,

  output logic             rst,                      // for the rest of the core, active high
  output logic             start,
  output logic [4:0]       avg_log2,
  input  wire logic        busy,
  input  wire logic        done,
  input  wire logic        overflow_seen,
  input  wire logic        gap_seen,
  input  wire logic [16:0] frames,
  input  wire logic [15:0] peak_bin,
  output logic [15:0]      rd_bin,
  input  wire logic [63:0] rd_data
);

  localparam logic [31:0] ID_VALUE = 32'h5350_4543;
  localparam logic [13:0] A_ID       = 14'(16'h0000 >> 2);
  localparam logic [13:0] A_CTRL     = 14'(16'h0004 >> 2);
  localparam logic [13:0] A_AVG_LOG2 = 14'(16'h0008 >> 2);
  localparam logic [13:0] A_STATUS   = 14'(16'h000C >> 2);
  localparam logic [13:0] A_FRAMES   = 14'(16'h0010 >> 2);
  localparam logic [13:0] A_PEAK_BIN = 14'(16'h0014 >> 2);

  assign s_axi_bresp = 2'b00;
  assign s_axi_rresp = 2'b00;

  // ------------------------------------------------------------------- writes
  // The address and the data may arrive in either order, so each has its own
  // holding register, and the write happens when both are full.
  logic        have_addr, have_data;
  logic [13:0] waddr;
  logic [31:0] wdata;
  logic        wbyte0;
  logic        soft_reset;

  assign s_axi_awready = ~have_addr;
  assign s_axi_wready  = ~have_data;

  always_ff @(posedge clk) begin
    start      <= 1'b0;
    soft_reset <= 1'b0;
    if (s_axi_awvalid && s_axi_awready) begin
      have_addr <= 1'b1;
      waddr     <= s_axi_awaddr[15:2];
    end
    if (s_axi_wvalid && s_axi_wready) begin
      have_data <= 1'b1;
      wdata     <= {s_axi_wstrb[3] ? s_axi_wdata[31:24] : 8'h00, s_axi_wstrb[2] ? s_axi_wdata[23:16] : 8'h00,
                    s_axi_wstrb[1] ? s_axi_wdata[15:8]  : 8'h00, s_axi_wstrb[0] ? s_axi_wdata[7:0]   : 8'h00};
      wbyte0    <= s_axi_wstrb[0];
    end
    if (have_addr && have_data && !s_axi_bvalid) begin
      have_addr    <= 1'b0;
      have_data    <= 1'b0;
      s_axi_bvalid <= 1'b1;
      if (wbyte0) begin
        case (waddr)
          A_CTRL: begin
            start      <= wdata[0] & ~wdata[1] & ~busy;
            soft_reset <= wdata[1];
          end
          A_AVG_LOG2: avg_log2 <= (wdata > 32'd16) ? 5'd16 : wdata[4:0];
          default: ;
        endcase
      end
    end
    if (s_axi_bvalid && s_axi_bready) s_axi_bvalid <= 1'b0;

    // The soft reset leaves the bus and AVG_LOG2 alone, or the write that asked
    // for it would never be answered.
    rst <= ~aresetn | soft_reset;
    if (!aresetn) begin
      have_addr    <= 1'b0;
      have_data    <= 1'b0;
      s_axi_bvalid <= 1'b0;
      start        <= 1'b0;
      soft_reset   <= 1'b0;
      avg_log2     <= '0;
    end
  end

  // -------------------------------------------------------------------- reads
  // Every read takes the same few clocks, enough for the RAM's two.
  typedef enum logic [2:0] {R_IDLE, R_DECODE, R_RAM1, R_RAM2, R_DATA, R_RESP} rstate_t;
  rstate_t     rstate;
  logic [13:0] raddr;
  logic [13:0] offset;                               // 32-bit words into the power window
  logic        in_power, was_done;

  assign s_axi_arready = (rstate == R_IDLE);
  assign s_axi_rvalid  = (rstate == R_RESP);
  assign rd_bin        = {3'b000, offset[13:1]};

  always_ff @(posedge clk) begin
    case (rstate)
      R_IDLE: if (s_axi_arvalid) begin
        raddr  <= s_axi_araddr[15:2];
        rstate <= R_DECODE;
      end
      R_DECODE: begin
        offset   <= raddr - 14'h0400;
        in_power <= (raddr >= 14'h0400) && (raddr < 14'(32'h0400 + 2 * N));
        rstate   <= R_RAM1;
      end
      R_RAM1: begin                                  // rd_bin is at the RAM's address pins
        was_done <= done;
        rstate   <= R_RAM2;
      end
      R_RAM2: rstate <= R_DATA;                      // the word is in the RAM's first register
      R_DATA: begin                                  // and now in its output register
        s_axi_rdata <= '0;
        if (in_power) begin
          // done both then and now: the averager did not hold the read port in between
          if (was_done && done) s_axi_rdata <= offset[0] ? rd_data[63:32] : rd_data[31:0];
        end else begin
          case (raddr)
            A_ID:       s_axi_rdata <= ID_VALUE;
            A_AVG_LOG2: s_axi_rdata <= 32'(avg_log2);
            A_STATUS:   s_axi_rdata <= {28'b0, gap_seen, overflow_seen, done, busy};
            A_FRAMES:   s_axi_rdata <= 32'(frames);
            A_PEAK_BIN: s_axi_rdata <= 32'(peak_bin);
            default: ;
          endcase
        end
        rstate <= R_RESP;
      end
      default: if (s_axi_rready) rstate <= R_IDLE;   // R_RESP
    endcase
    if (!aresetn) rstate <= R_IDLE;
  end

  logic unused;
  assign unused = ^{s_axi_awprot, s_axi_arprot, s_axi_awaddr[1:0], s_axi_araddr[1:0]};

endmodule

`default_nettype wire
