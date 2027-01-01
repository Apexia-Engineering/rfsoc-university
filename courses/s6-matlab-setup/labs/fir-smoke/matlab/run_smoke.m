% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%
% The smoke test: simulate the FIR in MATLAB, then generate Verilog from it.
% Run `make vectors` in the lab folder first. Needs HDL Coder, and no Vivado.
%   >> cd courses/s6-matlab-setup/labs/fir-smoke/matlab
%   >> run_smoke
% Written from MathWorks documentation and not yet run: see the lesson's stamp.

fir_tb                                          % step 1: the numbers, in MATLAB

hdlcfg = coder.config('hdl');                   % step 2: the hardware
hdlcfg.TestBenchName = 'fir_tb';
hdlcfg.TargetLanguage = 'Verilog';
hdlcfg.GenerateHDLTestBench = true;
codegen -config hdlcfg fir_core

listing = dir(fullfile('codegen', 'fir_core', 'hdlsrc', '*.v'));
fprintf('%s\n', listing.name);
fprintf(['Now, in a shell in the lab folder:\n' ...
         '  make matlab\n' ...
         '  make rtl DUT=matlab/codegen/fir_core/hdlsrc/fir_core.v\n']);
