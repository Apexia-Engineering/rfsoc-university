// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// axis_capture: cut one packet of a known length out of a stream that cannot wait.
// RFSoC University, 120 module 11 (your turn).
//
//   arm        one clock high: take the next capture. Ignored while busy or if beats is 0
//   trig_en    0: start with the next valid beat.  1: start with the first valid beat with trig high
//   beats      length of the packet, 1 to 2^24 - 1. Read at arm
//   overflow   a beat could not be handed over and was lost. Holds until the next arm
//   gap        a clock inside the capture carried no beat. Holds until the next arm
//
// The RF-ADC ignores TREADY, so this is the one place where "the far side is not
// ready" turns into a lost sample. It is therefore the one place that has to say so.
// The packet always ends after `beats` beats, lost ones not counted, so the DMA
// finishes and software can read the flag.
//
// Plain Verilog-2001: a Vivado block design takes it as a module reference.

`default_nettype none

module axis_capture #(
  parameter integer WIDTH = 32
) (
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axis:m_axis, ASSOCIATED_RESET aresetn" *)
  input  wire             aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire             aresetn,

  input  wire             arm,
  input  wire             trig_en,
  input  wire             trig,
  input  wire [23:0]      beats,
  output wire             busy,
  output reg              done,
  output reg              overflow,
  output reg              gap,

  input  wire [WIDTH-1:0] s_axis_tdata,
  input  wire             s_axis_tvalid,
  output wire             s_axis_tready,

  output reg  [WIDTH-1:0] m_axis_tdata,
  output reg              m_axis_tvalid,
  output reg              m_axis_tlast,
  input  wire             m_axis_tready
);

  localparam [1:0] IDLE = 2'd0, ARMED = 2'd1, RUN = 2'd2, DRAIN = 2'd3;

  reg [1:0]  state;
  reg        wait_trig;
  reg [23:0] left;                       // beats still to load, less one

  wire first    = (state == ARMED) & s_axis_tvalid & (trig | ~wait_trig);
  wire wanted   = first | ((state == RUN) & s_axis_tvalid);

  // TODO 1: can_load is true when the output register is empty or is being emptied now.
  wire can_load = 1'b1;
  wire unused   = m_axis_tready;         // delete this line when TODO 1 uses it
  wire load     = wanted & can_load;

  // What the FPGA powers up with. The FIFO behind this has no reset and must not see an X.
  initial begin
    state         = IDLE;
    m_axis_tvalid = 1'b0;
  end

  assign s_axis_tready = 1'b1;
  assign busy          = (state != IDLE);

  always @(posedge aclk) begin
    // The output register. Once TVALID is high, nothing may change until TREADY.
    if (can_load) m_axis_tvalid <= load;
    if (load) begin
      m_axis_tdata <= s_axis_tdata;
      m_axis_tlast <= 1'b0;              // TODO 2: high on the last beat only. `left` counts down
      left         <= left - 24'd1;
    end

    // TODO 3: set overflow when a beat is wanted and the output register cannot take it.
    // TODO 4: set gap when a clock in RUN brings no beat.

    case (state)
      IDLE:
        if (arm & (beats != 24'd0)) begin
          state     <= ARMED;
          wait_trig <= trig_en;
          left      <= beats - 24'd1;
          done      <= 1'b0;
          overflow  <= 1'b0;
          gap       <= 1'b0;
        end
      ARMED: if (first) state <= (load & (left == 24'd0)) ? DRAIN : RUN;
      RUN:   if (load & (left == 24'd0)) state <= DRAIN;
      default:                           // DRAIN: the last beat waits in the register
        if (can_load) begin
          state <= IDLE;
          done  <= 1'b1;
        end
    endcase

    if (~aresetn) begin
      state         <= IDLE;
      m_axis_tvalid <= 1'b0;
      done          <= 1'b0;
      overflow      <= 1'b0;
      gap           <= 1'b0;
    end
  end

endmodule

`default_nettype wire
