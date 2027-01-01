% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%
% The testbench HDL Coder runs to learn the input types and to record test vectors.
% It reads ../vectors/x.txt, calls fir_core once per clock and writes ../vectors/y_matlab.txt.

here = fileparts(mfilename('fullpath'));
vectors = fullfile(here, '..', 'vectors');
xInt = readmatrix(fullfile(vectors, 'x.txt'));
yInt = zeros(size(xInt));

clear fir_core                                  % empties the persistent variables: a reset
n = 0;
for k = 1:numel(xInt) + 1                       % one extra call to read the last output
    haveInput = k <= numel(xInt);
    if haveInput
        % The stored integer goes in untouched: reinterpretcast changes the meaning, not the bits.
        x = reinterpretcast(int16(xInt(k)), numerictype(1, 16, 15));
    else
        x = fi(0, 1, 16, 15);
    end
    [y, v] = fir_core(x, haveInput);
    if v
        n = n + 1;
        yInt(n) = double(storedInteger(y));
    end
end

assert(n == numel(xInt), 'fir_core returned %d outputs for %d inputs', n, numel(xInt));
writematrix(yInt, fullfile(vectors, 'y_matlab.txt'));

expected = readmatrix(fullfile(vectors, 'y_expected.txt'));
fprintf('%d samples, %d differ from the Python model\n', n, nnz(yInt ~= expected));
