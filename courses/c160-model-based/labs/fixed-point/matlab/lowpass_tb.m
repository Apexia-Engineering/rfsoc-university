% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%
% Testbench for lowpass_hdl, and the overflow experiment from ../real_data.py in MATLAB.
% Written from MathWorks documentation and not yet run: see the lesson's stamp.

rng(3);
n = 0:3999;
sweep = [];
for f = linspace(0.001, 0.499, 50)
    sweep = [sweep, 0.95 * sin(2*pi*f*n)];                   %#ok<AGROW>
end
noise = min(max(10^(-10/20) * randn(1, 2e5), -0.95), 0.95);
data  = repelem(0.8 * (2*randi([0 1], 1, 5e4) - 1), 4);

h = lowpass_coeffs();
names = {'tone sweep', 'wideband noise', 'square data'};
signals = {sweep, noise, data};
for s = 1:numel(signals)
    x = double(fi(signals{s}, 1, 16, 15));                   % rounded to what the ADC would give
    exact = filter(h, 1, x);                                 % exact: 36 bits fit in a double
    y = fi(exact, 1, 16, 15, 'RoundingMethod', 'Convergent', 'OverflowAction', 'Wrap');
    wrong = nnz(abs(double(y) - exact) > 2^-15);
    fprintf('%-16s peak %.4f, %d of %d samples wrapped\n', names{s}, max(abs(exact)), wrong, numel(x));
end

% The hardware-ready filter, one sample per call, on the input that hurts.
clear lowpass_hdl
x = fi(data(1:2000), 1, 16, 15);
out = zeros(1, 0);
for k = 1:numel(x) + 200                                     % the extra calls flush the latency
    if k <= numel(x)
        [y, v] = lowpass_hdl(x(k), true);
    else
        [y, v] = lowpass_hdl(fi(0, 1, 16, 15), false);
    end
    if v
        out(end + 1) = double(y);                            %#ok<SAGROW>
    end
end
want = filter(h, 1, double(x));
err = max(abs(out(1:numel(out)) - want(1:numel(out))));
fprintf('lowpass_hdl: %d outputs, largest error %.2f LSB of the output type\n', numel(out), err * 2^14);
