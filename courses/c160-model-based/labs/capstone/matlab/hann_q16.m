function w = hann_q16()
% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%#codegen
% The capstone's window: periodic Hann, 4096 points, as integers over 2^16. Values that would
% round to 1.0 are held at 65535, the largest number an unsigned 16-bit fraction can hold.
n = 0:4095;
w = min(round(65536 * (0.5 - 0.5 * cos(2*pi*n/4096))), 65535) / 65536;
end
