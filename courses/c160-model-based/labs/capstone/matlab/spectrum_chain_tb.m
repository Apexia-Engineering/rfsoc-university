% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%
% Testbench: the samples in ../vectors/iq.txt through spectrum_chain, averaged and reordered the
% way the capstone's averager does it, written to ../vectors/p_matlab.txt.
% Run `make vectors` in the lab folder first. Written from MathWorks documentation and not yet
% run: see the lesson's stamp.

here = fileparts(mfilename('fullpath'));
vectors = fullfile(here, '..', 'vectors');
iq = readmatrix(fullfile(vectors, 'iq.txt'));
N = 4096;
frames = size(iq, 1) / N;
k = log2(frames);

clear spectrum_chain                                    % empties its registers: a reset
T = numerictype(1, 16, 15);
p = zeros(N * frames, 1);
got = 0;
call = 0;
while got < N * frames
    call = call + 1;
    assert(call < 10 * N * frames, 'no output: %d of %d powers after %d calls', got, N * frames, call);
    have = call <= size(iq, 1);
    if have
        x = complex(reinterpretcast(int16(iq(call, 1)), T), reinterpretcast(int16(iq(call, 2)), T));
    else
        x = complex(fi(0, 1, 16, 15), fi(0, 1, 16, 15));
    end
    [pwr, start, v] = spectrum_chain(x, have);
    if v
        assert(start == (mod(got, N) == 0), 'startOut is not at the start of a frame');
        got = got + 1;
        p(got) = double(storedInteger(pwr));            % 48 bits: exact in a double
    end
end

% Bin of output m is m with its 12 bits reversed.
m = (0:N-1)';
order = bin2dec(fliplr(dec2bin(m, 12)));
words = zeros(N, 1, 'uint64');
for f = 1:frames
    words(order + 1) = words(order + 1) + bitshift(uint64(p((f-1)*N + (1:N))), 16 - k);
end

out = fopen(fullfile(vectors, 'p_matlab.txt'), 'w');
fprintf(out, '%lu\n', words);
fclose(out);
fprintf('%d calls for %d frames. Now: make compare FILE=vectors/p_matlab.txt\n', call, frames);
