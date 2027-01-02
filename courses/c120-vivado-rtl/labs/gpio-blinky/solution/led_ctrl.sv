// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Four LEDs that software controls through one 32-bit register, and a second register that
// software can read. An AXI GPIO block holds both.
//
//   ctrl   bits 3:0     which LEDs are on
//          bits 15:8    brightness: 0 is off, 255 is fully on
//          bit 16       led[0] beats once a second instead of showing bit 0
//   status bits 3:0     the slide switches
//          bits 7:4     the push buttons
//          bits 31:8    milliseconds since reset, counted with this clock
module led_ctrl #(
    parameter int CLK_HZ  = 100_000_000,
    parameter int PWM_DIV = 256  // clocks per brightness step
) (
    input  logic        clk,
    input  logic        resetn,  // low means reset
    /* verilator lint_off UNUSEDSIGNAL */
    input  logic [31:0] ctrl,    // the bits not listed above are free for later
    /* verilator lint_on UNUSEDSIGNAL */
    output logic [31:0] status,
    input  logic [3:0]  sw,
    input  logic [3:0]  pb,
    output logic [3:0]  led
);

  localparam int MS_CLOCKS = CLK_HZ / 1000;
  localparam int W = $clog2(MS_CLOCKS);

  logic [W-1:0] ms_div = '0;
  logic [23:0]  ms_count = '0;
  logic [8:0]   beat_div = '0;
  logic         beat = 1'b0;

  logic [$clog2(PWM_DIV)-1:0] prescale = '0;
  logic [7:0]                 step = '0;
  // Switches and buttons have no clock of their own, so they pass through two flip-flops first.
  (* ASYNC_REG = "TRUE" *) logic [7:0] inputs_meta = '0;
  (* ASYNC_REG = "TRUE" *) logic [7:0] inputs = '0;

  always_ff @(posedge clk) begin
    inputs_meta <= {pb, sw};
    inputs      <= inputs_meta;
  end

  // One tick per millisecond, and everything slow is counted in ticks.
  always_ff @(posedge clk) begin
    if (!resetn) begin
      ms_div   <= '0;
      ms_count <= '0;
      beat_div <= '0;
      beat     <= 1'b0;
    end else if (ms_div == W'(MS_CLOCKS - 1)) begin
      ms_div   <= '0;
      ms_count <= ms_count + 1'b1;
      if (beat_div == 9'd499) begin
        beat_div <= '0;
        beat     <= ~beat;
      end else begin
        beat_div <= beat_div + 1'b1;
      end
    end else begin
      ms_div <= ms_div + 1'b1;
    end
  end

  // 255 steps, not 256. Then brightness 0 is never on and brightness 255 is never off.
  always_ff @(posedge clk) begin
    if (!resetn) begin
      prescale <= '0;
      step    <= '0;
    end else if (prescale == $bits(prescale)'(PWM_DIV - 1)) begin
      prescale <= '0;
      step    <= (step == 8'd254) ? '0 : step + 1'b1;
    end else begin
      prescale <= prescale + 1'b1;
    end
  end

  always_ff @(posedge clk) begin
    if (!resetn) begin
      led <= '0;
    end else begin
      led <= ctrl[3:0];
      if (ctrl[16]) led[0] <= beat;
      if (step >= ctrl[15:8]) led <= '0;
    end
  end

  assign status = {ms_count, inputs};

endmodule
