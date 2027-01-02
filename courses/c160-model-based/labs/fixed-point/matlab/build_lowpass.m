% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%
% Verilog from lowpass_hdl.m. Needs HDL Coder and DSP HDL Toolbox, and no Vivado.
% Written from MathWorks documentation and not yet run: see the lesson's stamp.

hdlcfg = coder.config('hdl');
hdlcfg.TestBenchName = 'lowpass_tb';
hdlcfg.TargetLanguage = 'Verilog';
hdlcfg.GenerateHDLTestBench = true;
codegen -config hdlcfg lowpass_hdl
