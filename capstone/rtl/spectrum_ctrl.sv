// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Runs the instrument: takes exactly N * 2^k consecutive samples after a start,
// numbers them, and watches for the two things that spoil a run, a clock with
// no sample (gap) and a sample that hit the end of its range or was lost
// upstream (overflow). This looks at I and Q only. One real tone that clips the
// ADC reaches half of their range, so the converter's own over-range flag is the
// one that reports it.
//
//   IDLE  -> start ->  FILL  -> last sample of the last frame ->  FLUSH  -> run_done -> IDLE
//
// The FFT holds N - 1 samples inside it, so the last frame comes out only when
// more samples go in. FLUSH pushes zeros, one per clock, whatever the input
// does, so a run always finishes even if the samples stop.

`default_nettype none

module spectrum_ctrl #(
  parameter int N = 4096
) (
  input  wire logic               clk,
  input  wire logic               rst,

  input  wire logic [31:0]        s_axis_tdata,      // {Q, I}
  input  wire logic               s_axis_tvalid,
  output logic                    s_axis_tready,
  input  wire logic               overflow_in,

  input  wire logic               start,
  input  wire logic [4:0]         avg_log2,
  input  wire logic               run_done,

  output logic [4:0]              run_log2,
  output logic                    busy,
  output logic                    done,
  output logic                    gap_seen,
  output logic                    overflow_seen,

  output logic                    out_valid,
  output logic                    out_sof,           // first sample of a frame of this run
  output logic [15:0]             out_index,         // 0 to N-1 within the frame
  output logic signed [15:0]      out_i,
  output logic signed [15:0]      out_q
);

  typedef enum logic [1:0] {IDLE, FILL, FLUSH} state_t;
  state_t      state;
  logic        started;                              // this run has taken its first sample
  logic [15:0] index;
  logic [16:0] frames_left;                          // after the one being taken

  // Register the input first: the converter can be far away on the die.
  logic [31:0] data_q;
  logic        valid_q, over_q;

  // A sample at the end of the 16-bit range was almost certainly clipped. The
  // test looks at the top 14 bits, because that is how many the RF-ADC fills.
  function automatic logic at_rail(input logic [13:0] x);
    at_rail = (x == 14'h1FFF) || (x == 14'h2000);
  endfunction

  assign s_axis_tready = 1'b1;
  assign busy          = (state != IDLE);

  always_ff @(posedge clk) begin
    data_q  <= s_axis_tdata;
    valid_q <= s_axis_tvalid & ~rst;
    over_q  <= overflow_in & ~rst;
  end

  always_ff @(posedge clk) begin
    out_valid <= 1'b0;
    out_sof   <= 1'b0;
    out_index <= index;
    out_i     <= signed'(data_q[15:0]);
    out_q     <= signed'(data_q[31:16]);

    case (state)
      IDLE: begin
        index       <= '0;
        started     <= 1'b0;
        frames_left <= (17'd1 << avg_log2) - 17'd1;
        if (start) begin
          state    <= FILL;
          done     <= 1'b0;
          run_log2 <= avg_log2;
        end
      end

      FILL: begin
        if (over_q || (valid_q && (at_rail(data_q[15:2]) || at_rail(data_q[31:18]))))
          overflow_seen <= 1'b1;
        if (valid_q) begin
          started   <= 1'b1;
          out_valid <= 1'b1;
          out_sof   <= (index == '0);
          if (index == 16'(N - 1)) begin
            index       <= '0;
            frames_left <= frames_left - 17'd1;
            if (frames_left == '0) state <= FLUSH;
          end else begin
            index <= index + 16'd1;
          end
        end else if (started) begin
          gap_seen <= 1'b1;
        end
      end

      default: begin                                 // FLUSH
        out_valid <= 1'b1;
        out_i     <= '0;
        out_q     <= '0;
        if (run_done) begin
          state <= IDLE;
          done  <= 1'b1;
        end
      end
    endcase

    if (rst) begin
      state         <= IDLE;
      done          <= 1'b0;
      gap_seen      <= 1'b0;
      overflow_seen <= 1'b0;
      run_log2      <= '0;
      out_valid     <= 1'b0;
      out_sof       <= 1'b0;
    end
  end

endmodule

`default_nettype wire
