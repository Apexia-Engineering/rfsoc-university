-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- cordic_rot: multiplies x + jy by 1.6468 * exp(j*phase) with shifts and adds only.
-- One register per stage, so it takes a new sample every clock. Latency 18.
-- RFSoC University, F4 module 5.
--
-- Write the stage. If the angle still to go is zero or more, turn by +atan(2**-i):
--   x gives up y / 2**i, y gains x / 2**i, and z loses ATAN entry i.
-- If it is negative, do the opposite. Use the old x and y on the right-hand side,
-- and make sure the shift keeps the sign.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity cordic_rot is
  port (
    clk   : in    std_logic;
    xi    : in    signed(15 downto 0);
    yi    : in    signed(15 downto 0);
    phase : in    signed(15 downto 0); -- a full turn is 2**16
    xo    : out   signed(17 downto 0);
    yo    : out   signed(17 downto 0)
  );
end entity cordic_rot;

architecture rtl of cordic_rot is

  constant STAGES : positive := 16;
  constant W      : positive := 22; -- 16 bits, 2 for growth, 4 guard bits below

  type vec_array is array(natural range <>) of signed(W - 1 downto 0);

  type ang_array is array(natural range <>) of signed(19 downto 0);

  type int_array is array(natural range <>) of integer;

  -- atan(2**-i) in units of a full turn / 2**20
  constant ATAN : int_array(0 to STAGES - 1) :=
  (
    131072,
    77376,
    40884,
    20753,
    10417,
    5213,
    2607,
    1304,
    652,
    326,
    163,
    81,
    41,
    20,
    10,
    5
  );

  signal x, y : vec_array(0 to STAGES);
  signal z    : ang_array(0 to STAGES); -- the angle still to go
  signal far  : std_logic;

begin

  -- The stages reach 99.9 degrees. Beyond +-90, take half a turn first: that is a sign flip.
  far <= phase(15) xor phase(14);

  process (clk)
  begin

    if rising_edge(clk) then
      if far = '1' then
        x(0) <= -shift_left(resize(xi, W), 4);
        y(0) <= -shift_left(resize(yi, W), 4);
      else
        x(0) <= shift_left(resize(xi, W), 4);
        y(0) <= shift_left(resize(yi, W), 4);
      end if;
      z(0) <= (phase(15) xor far) & phase(14 downto 0) & "0000";

      for i in 0 to STAGES - 1 loop

        x(i + 1) <= x(i);                                        -- your stage
        y(i + 1) <= y(i);
        z(i + 1) <= z(i);

      end loop;

      xo <= resize(shift_right(x(STAGES) + 8, 4), 18);           -- round the guard bits away
      yo <= resize(shift_right(y(STAGES) + 8, 4), 18);
    end if;

  end process;

end architecture rtl;
