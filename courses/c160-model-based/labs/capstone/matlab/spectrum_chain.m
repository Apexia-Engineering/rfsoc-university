function [pwrOut, startOut, validOut] = spectrum_chain(dataIn, validIn)
% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%#codegen
% Window, 4096-point FFT and power: the capstone's signal chain between its control logic and its
% averager. One complex sample per call, and one call is one clock.
%
%   dataIn    complex numerictype(1,16,15)     the samples, Q1.15
%   validIn   logical                          4096 of these make a frame, counted from reset
%   pwrOut    numerictype(0,48,44)             |X/4096|^2, in bit-reversed bin order
%   startOut  logical                          high with the first power of a frame
%   validOut  logical
%
% The FFT does not scale. Its words grow from 16 bits to 28, one bit for each of 12 stages, so
% every multiplier inside stays within 27 by 18 bits: one DSP slice each. Asking for 24 bits and
% scaling instead gives 24-bit twiddles, and every product then needs two.

F = fimath('RoundingMethod', 'Convergent', 'OverflowAction', 'Saturate', ...
           'ProductMode', 'FullPrecision', 'SumMode', 'FullPrecision');
W = fi(coder.const(hann_q16()), 0, 16, 16, F);          % worked out once: no cosine in the hardware

persistent fft4k n xReg wReg v1 xwReg v2 pReg sReg vReg
if isempty(fft4k)
    fft4k = dsphdl.FFT( ...
        'FFTLength',         4096, ...
        'Architecture',      'Streaming Radix 2^2', ...
        'BitReversedOutput', true, ...          % what the averager expects, and half the latency
        'Normalize',         false, ...         % let the word grow: see above
        'RoundingMethod',    'Convergent', ...
        'StartOutputPort',   true);
    n     = uint16(0);
    xReg  = complex(fi(0, 1, 16, 15, F), fi(0, 1, 16, 15, F));
    wReg  = fi(0, 0, 16, 16, F);
    v1    = false;
    xwReg = xReg;
    v2    = false;
    pReg  = fi(0, 0, 48, 44, F);
    sReg  = false;
    vReg  = false;
end

% Work from the output back to the input, so that every register is read before it is written.
pwrOut   = removefimath(pReg);
startOut = sReg;
validOut = vReg;

[y, s, v] = fft4k(removefimath(xwReg), v2);

% Dividing by 4096 costs nothing: the same 28 bits with the binary point moved 12 places.
x  = reinterpretcast(y, numerictype(1, 28, 27));
re = fi(real(x), 1, 24, 22, F);
im = fi(imag(x), 1, 24, 22, F);
pReg(:) = re * re + im * im;
sReg = s;
vReg = v;

xwReg(:) = complex(real(xReg) * wReg, imag(xReg) * wReg);
v2 = v1;

xReg(:) = dataIn;
wReg(:) = W(n + 1);
v1 = validIn;
if validIn
    if n == 4095
        n = uint16(0);
    else
        n = n + 1;
    end
end
end
