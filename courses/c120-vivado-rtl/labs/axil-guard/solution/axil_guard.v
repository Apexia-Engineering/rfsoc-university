// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// axil_guard: one AXI4-Lite port in, two out, and always an answer.
// RFSoC University, 120 module 6.
//
//   address hits port 0 or 1    forwarded, and the peripheral's answer comes back
//   address hits neither        DECERR at once, and no peripheral sees anything
//   peripheral stays silent     SLVERR after TIMEOUT clocks. The port is then blocked
//                               until reset: every later access gets SLVERR at once
//
// A port is BASEn, and 2^BITSn bytes long. One transaction at a time; a write waits
// until its address and its data are both there.
//
// A VALID that a silent peripheral never took stays high, because AXI does not
// allow the source to withdraw it. That is why a blocked port needs a reset.

`default_nettype none

module axil_guard #(
  parameter integer ADDR_W  = 16,
  parameter integer BASE0   = 0,
  parameter integer BITS0   = 12,
  parameter integer BASE1   = 8192,
  parameter integer BITS1   = 13,
  parameter integer TIMEOUT = 32
) (
  input  wire              aclk,
  input  wire              aresetn,

  input  wire [ADDR_W-1:0] s_axil_awaddr,
  input  wire              s_axil_awvalid,
  output wire              s_axil_awready,
  input  wire [31:0]       s_axil_wdata,
  input  wire [3:0]        s_axil_wstrb,
  input  wire              s_axil_wvalid,
  output wire              s_axil_wready,
  output wire [1:0]        s_axil_bresp,
  output wire              s_axil_bvalid,
  input  wire              s_axil_bready,
  input  wire [ADDR_W-1:0] s_axil_araddr,
  input  wire              s_axil_arvalid,
  output wire              s_axil_arready,
  output wire [31:0]       s_axil_rdata,
  output wire [1:0]        s_axil_rresp,
  output wire              s_axil_rvalid,
  input  wire              s_axil_rready,

  // bit 0 (and the low half of a bus) is port 0, bit 1 (and the high half) is port 1
  // m_axil_addr is both the write and the read address: there is only one transaction
  output reg  [2*ADDR_W-1:0] m_axil_addr,
  output reg  [63:0]       m_axil_wdata,
  output reg  [7:0]        m_axil_wstrb,
  output reg  [1:0]        m_axil_awvalid,
  input  wire [1:0]        m_axil_awready,
  output reg  [1:0]        m_axil_wvalid,
  input  wire [1:0]        m_axil_wready,
  input  wire [3:0]        m_axil_bresp,
  input  wire [1:0]        m_axil_bvalid,
  output wire [1:0]        m_axil_bready,
  output reg  [1:0]        m_axil_arvalid,
  input  wire [1:0]        m_axil_arready,
  input  wire [63:0]       m_axil_rdata,
  input  wire [3:0]        m_axil_rresp,
  input  wire [1:0]        m_axil_rvalid,
  output wire [1:0]        m_axil_rready,

  output wire [1:0]        blocked
);

  localparam [1:0] SLVERR = 2'b10, DECERR = 2'b11;   // OKAY is 2'b00
  localparam [ADDR_W-1:0] B0 = BASE0[ADDR_W-1:0], B1 = BASE1[ADDR_W-1:0];
  localparam [1:0] IDLE = 2'd0, WAITING = 2'd1, ANSWER = 2'd2;

  reg [1:0]        state;
  reg              writing;
  reg [1:0]        sel;                // which port the open transaction went to
  reg [31:0]       rdata;
  reg [1:0]        resp;

  // ---------------------------------------------------------------- accept one transaction
  wire take_wr = (state == IDLE) && s_axil_awvalid && s_axil_wvalid;
  wire take_rd = (state == IDLE) && s_axil_arvalid && !take_wr;
  assign s_axil_awready = take_wr;
  assign s_axil_wready  = take_wr;
  assign s_axil_arready = take_rd;

  // ---------------------------------------------------------------- decode: only the upper bits
  wire [ADDR_W-1:0] new_addr = take_wr ? s_axil_awaddr : s_axil_araddr;
  wire [1:0] hit;
  assign hit[0] = (new_addr >> BITS0) == (B0 >> BITS0);
  assign hit[1] = (new_addr >> BITS1) == (B1 >> BITS1);
  wire [1:0] go = hit & ~blocked;

  // ---------------------------------------------------------------- the peripheral's answer
  wire [1:0] done       = sel & (writing ? m_axil_bvalid : m_axil_rvalid);
  wire [1:0] their_resp = writing ? (sel[1] ? m_axil_bresp[3:2] : m_axil_bresp[1:0])
                                  : (sel[1] ? m_axil_rresp[3:2] : m_axil_rresp[1:0]);
  assign m_axil_bready = (state == WAITING &&  writing) ? sel : 2'b00;
  assign m_axil_rready = (state == WAITING && !writing) ? sel : 2'b00;

  // ---------------------------------------------------------------- the guard
  reg  [1:0]  blocked_r;
  reg  [15:0] waited;                  // clocks spent waiting in the open transaction
  wire        timed_out = (state == WAITING) && (waited == TIMEOUT[15:0] - 16'd1);

  always @(posedge aclk) begin
    if (!aresetn) begin
      waited    <= 16'd0;
      blocked_r <= 2'b00;
    end else begin
      waited <= (state == WAITING) ? waited + 16'd1 : 16'd0;
      if (timed_out && done == 2'b00) blocked_r <= blocked_r | sel;
    end
  end
  assign blocked = blocked_r;

  // ---------------------------------------------------------------- the transaction
  always @(posedge aclk) begin
    if (!aresetn) begin
      state          <= IDLE;
      m_axil_awvalid <= 2'b00;
      m_axil_wvalid  <= 2'b00;
      m_axil_arvalid <= 2'b00;
    end else begin
      // a VALID drops when its READY has answered it, and for no other reason
      m_axil_awvalid <= m_axil_awvalid & ~m_axil_awready;
      m_axil_wvalid  <= m_axil_wvalid  & ~m_axil_wready;
      m_axil_arvalid <= m_axil_arvalid & ~m_axil_arready;

      case (state)
        IDLE: if (take_wr || take_rd) begin
          writing <= take_wr;
          rdata   <= 32'hDEADDEAD;     // what a failed read returns
          sel     <= go;
          if (go[0]) begin             // a port's bus moves only when the port is used
            m_axil_addr[ADDR_W-1:0] <= new_addr;
            m_axil_wdata[31:0]      <= s_axil_wdata;
            m_axil_wstrb[3:0]       <= s_axil_wstrb;
          end
          if (go[1]) begin
            m_axil_addr[2*ADDR_W-1:ADDR_W] <= new_addr;
            m_axil_wdata[63:32]            <= s_axil_wdata;
            m_axil_wstrb[7:4]              <= s_axil_wstrb;
          end
          if (go != 2'b00) begin
            if (take_wr) begin
              m_axil_awvalid <= m_axil_awvalid | go;
              m_axil_wvalid  <= m_axil_wvalid  | go;
            end else
              m_axil_arvalid <= m_axil_arvalid | go;
            state <= WAITING;
          end else begin
            resp  <= (hit == 2'b00) ? DECERR : SLVERR;
            state <= ANSWER;
          end
        end

        WAITING: if (done != 2'b00) begin
          if (!writing) rdata <= sel[1] ? m_axil_rdata[63:32] : m_axil_rdata[31:0];
          resp  <= their_resp;
          state <= ANSWER;
        end else if (timed_out) begin
          resp  <= SLVERR;
          state <= ANSWER;
        end

        default: if (writing ? s_axil_bready : s_axil_rready) state <= IDLE;
      endcase
    end
  end

  assign s_axil_bvalid = (state == ANSWER) &&  writing;
  assign s_axil_rvalid = (state == ANSWER) && !writing;
  assign s_axil_bresp  = resp;
  assign s_axil_rresp  = resp;
  assign s_axil_rdata  = rdata;

endmodule

`default_nettype wire
