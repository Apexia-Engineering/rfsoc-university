% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%
% Verilog for the capstone's signal chain. Needs HDL Coder and DSP HDL Toolbox, and no Vivado.
% Written from MathWorks documentation and not yet run: see the lesson's stamp.

fprintf('FFT latency: %d clocks\n', getLatency(dsphdl.FFT('FFTLength', 4096, 'Normalize', false)));

spectrum_chain_tb                                       % the numbers first

hdlcfg = coder.config('hdl');
hdlcfg.TestBenchName = 'spectrum_chain_tb';
hdlcfg.TargetLanguage = 'Verilog';
hdlcfg.InputPipeline = 1;
hdlcfg.OutputPipeline = 1;
hdlcfg.DistributedPipelining = true;                    % let the tool move registers into the logic
codegen -config hdlcfg spectrum_chain
