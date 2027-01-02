function h = fir_coeffs()
% SPDX-FileCopyrightText: 2026 Apexia LLC
% SPDX-License-Identifier: MIT
%#codegen
% The same integers as fir_model.py prints with --matlab. Integers over a power of two are
% exact in double, so no rounding happens when they become fi.
h = [78 -30 -390 -817 -273 2259 6231 9325 9325 6231 2259 -273 -817 -390 -30 78] / 2^15;
end
