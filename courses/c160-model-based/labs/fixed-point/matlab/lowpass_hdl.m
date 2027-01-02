function [y, validOut] = lowpass_hdl(x, validIn)
% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%#codegen
% The 63-tap low-pass as a hardware-ready object from DSP HDL Toolbox.
%   x   numerictype(1,16,15)      y   numerictype(1,16,14): one more bit left of the binary
%                                     point, because the filter's worst-case gain is 1.76
%
% Three properties are set that have surprising defaults. The output type is full precision, and
% with a type of your own the object rounds by Floor and wraps on overflow unless told otherwise.
% A fi does the opposite: Nearest and Saturate.

persistent fir
if isempty(fir)
    fir = dsphdl.FIRFilter( ...
        'Numerator',            coder.const(lowpass_coeffs()), ...
        'FilterStructure',      'Direct form systolic', ...
        'CoefficientsDataType', numerictype(1, 16, 15), ...
        'OutputDataType',       numerictype(1, 16, 14), ...
        'RoundingMethod',       'Convergent', ...
        'OverflowAction',       'Saturate');
end
[y, validOut] = fir(x, validIn);
end
