function [y, validOut] = fir_step(x, validIn)
% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%#codegen
% The code for the MATLAB Function block inside the DUT subsystem of fir_stream.slx.
% The S6 smoke-test filter: 16 taps, sfix16_En15 in and out, one register on the output.
F = fimath('RoundingMethod', 'Convergent', 'OverflowAction', 'Saturate', ...
           'ProductMode', 'FullPrecision', 'SumMode', 'FullPrecision');
h = fi([78 -30 -390 -817 -273 2259 6231 9325 9325 6231 2259 -273 -817 -390 -30 78] / 2^15, 1, 16, 15, F);
persistent taps yReg vReg
if isempty(taps)
    taps = fi(zeros(1, 16), 1, 16, 15, F);
    yReg = fi(0, 1, 16, 15, F);
    vReg = false;
end
y = removefimath(yReg);
validOut = vReg;
if validIn
    taps(2:16) = taps(1:15);
    taps(1) = x;
    acc = fi(0, 1, 36, 30, F);
    for k = 1:16
        acc(:) = acc + h(k) * taps(k);
    end
    yReg(:) = acc;
end
vReg = validIn;
end
