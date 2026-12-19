-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- majority3: y is '1' when at least two of a, b and c are '1'.
-- RFSoC University, F2 module 3.
--
-- Your turn. Below the use clause, write:
--   1. an entity called majority3 with three std_logic inputs a, b, c
--      and one std_logic output y;
--   2. an architecture called rtl that drives y with one concurrent
--      assignment.
-- Then run: make test

library ieee;
use ieee.std_logic_1164.all;
