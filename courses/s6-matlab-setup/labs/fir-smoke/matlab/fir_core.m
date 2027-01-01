function [y, validOut] = fir_core(x, validIn)
% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%#codegen
% 16-tap low-pass FIR, one sample per call, one register on the output.
%   x        numerictype(1,16,15)     validIn    logical
%   y        numerictype(1,16,15)     validOut   logical, one call after validIn
%
% One call of this function is one clock cycle of the hardware. A persistent variable is a
% register: it is read before it is written, so the value read is last clock's.

F = fimath('RoundingMethod', 'Convergent', 'OverflowAction', 'Saturate', ...
           'ProductMode', 'FullPrecision', 'SumMode', 'FullPrecision');
h = fi(coder.const(fir_coeffs()), 1, 16, 15, F);    % a table, worked out before any hardware

persistent taps yReg vReg
if isempty(taps)
    taps = fi(zeros(1, 16), 1, 16, 15, F);
    yReg = fi(0, 1, 16, 15, F);
    vReg = false;
end

y = removefimath(yReg);                 % read the output registers first
validOut = vReg;

if validIn
    taps(2:16) = taps(1:15);            % shift, then put the new sample in front
    taps(1) = x;
    acc = fi(0, 1, 36, 30, F);          % 32-bit products, 4 bits of growth for 16 of them
    for k = 1:16
        acc(:) = acc + h(k) * taps(k);  % (:) keeps the 36-bit type; without it acc would grow
    end
    yReg(:) = acc;                      % rounds and saturates here, once, by the rules in F
end
vReg = validIn;
end
