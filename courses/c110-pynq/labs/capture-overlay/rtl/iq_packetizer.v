// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// iq_packetizer: cuts one packet out of an endless stream of samples for an AXI DMA.
//
//   {Q, I} samples, one per clock  ->  128-bit beats, four samples each, oldest in the
//   low bits  ->  TLAST on the last beat of the packet
//
// control, from a register in another clock domain:
//   31      start. Every change of this bit asks for one packet
//   23:0    beats in the packet. Write it first, then change bit 31 in a second write
// status:
//   31      busy
//   30      lost: the DMA side was too slow and at least one beat was thrown away
//   29      gap: a clock inside the packet carried no sample
//   28      start, as this block last saw it. An AXI GPIO reads 0 for its own output bits,
//           so this is the only place where software can find out which way to change bit 31
//   23:0    beats handed over so far
//
// The packet always ends. If beats are lost it runs on until the requested number has
// been delivered, so TLAST arrives, the DMA finishes, and software reads `lost`.

`default_nettype none

module iq_packetizer (
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axis:m_axis, ASSOCIATED_RESET aresetn" *)
  input  wire         aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire         aresetn,

  input  wire [31:0]  control,
  output wire [31:0]  status,

  input  wire [31:0]  s_axis_tdata,
  input  wire         s_axis_tvalid,
  output wire         s_axis_tready,

  output reg  [127:0] m_axis_tdata,
  output wire [15:0]  m_axis_tkeep,
  output reg          m_axis_tvalid,
  output reg          m_axis_tlast,
  input  wire         m_axis_tready
);

  // The start bit comes from another clock: two flip-flops, then one more to see it change.
  (* ASYNC_REG = "TRUE" *) reg [1:0] start_sync;
  reg         start_seen;
  wire        start = start_sync[1] ^ start_seen;

  reg         filling;                   // samples of this packet are still being collected
  reg  [1:0]  phase;                     // which quarter of the beat comes next
  reg  [95:0] partial;                   // the first three samples of the beat
  reg  [23:0] left;                      // beats still to hand to the output register
  reg  [23:0] sent;                      // beats the DMA side has taken
  reg         started, lost, gap;

  wire beat_done = filling & s_axis_tvalid & (phase == 2'd3);
  wire can_load  = ~m_axis_tvalid | m_axis_tready;

  assign s_axis_tready = 1'b1;
  assign m_axis_tkeep  = 16'hFFFF;
  assign status        = {filling | m_axis_tvalid, lost, gap, start_seen, 4'd0, sent};

  always @(posedge aclk) begin
    start_sync <= {start_sync[0], control[31]};
    start_seen <= start_sync[1];

    if (m_axis_tvalid & m_axis_tready) begin
      m_axis_tvalid <= 1'b0;
      m_axis_tlast  <= 1'b0;
      sent          <= sent + 24'd1;
    end

    if (filling) begin
      if (s_axis_tvalid) begin
        started <= 1'b1;
        phase   <= phase + 2'd1;
        case (phase)
          2'd0:    partial[31:0]  <= s_axis_tdata;
          2'd1:    partial[63:32] <= s_axis_tdata;
          2'd2:    partial[95:64] <= s_axis_tdata;
          default: ;
        endcase
      end else if (started) begin
        gap <= 1'b1;
      end

      if (beat_done & can_load) begin
        m_axis_tdata  <= {s_axis_tdata, partial};
        m_axis_tvalid <= 1'b1;
        m_axis_tlast  <= (left == 24'd1);
        left          <= left - 24'd1;
        if (left == 24'd1) filling <= 1'b0;
      end else if (beat_done) begin
        lost <= 1'b1;
      end
    end else if (start & ~m_axis_tvalid & (control[23:0] != 24'd0)) begin
      filling <= 1'b1;
      phase   <= 2'd0;
      left    <= control[23:0];
      sent    <= 24'd0;
      started <= 1'b0;
      lost    <= 1'b0;
      gap     <= 1'b0;
    end

    if (!aresetn) begin
      start_seen    <= start_sync[1];    // no packet from whatever the bit was during reset
      filling       <= 1'b0;
      m_axis_tvalid <= 1'b0;
      m_axis_tlast  <= 1'b0;
      phase         <= 2'd0;
      left          <= 24'd0;
      sent          <= 24'd0;
      started       <= 1'b0;
      lost          <= 1'b0;
      gap           <= 1'b0;
    end
  end

  wire unused_ok = &{1'b0, control[30:24]};

endmodule

`default_nettype wire
