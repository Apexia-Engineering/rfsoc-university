// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// beat_if: the wires of a beat stream, as one named bundle. A modport says who drives what.

interface beat_if (
    input logic clk
);

  logic               valid;
  capture_pkg::beat_t beat;

  modport source(output valid, output beat, input clk);
  modport sink(input valid, input beat, input clk);

endinterface
