-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- deemphasis: a one-pole low-pass that undoes the transmitter's pre-emphasis.
--   s <= s + alpha * (x - s)
-- The register s keeps 8 more fractional bits than the audio. Without them the
-- small steps round to nothing and the output sticks.
-- golden.deemphasis() is the model.
-- RFSoC University, F8 module 9.
--
-- Your turn. Rounding, the output and the valid bits are done. This version
-- passes the audio straight through. Write the three steps of the filter:
--   err  <= the input, moved up by FRAC bits, minus s
--   step <= err times ALPHA (17 signed bits hold it)
--   s    <= s plus step, rounded and shifted right by 16, but only when v2 is high
-- golden.deemphasis() is the model, and `make test BLOCK=deemph HDL=vhdl` checks it.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity deemphasis is
  generic (
    ALPHA : integer := 15895; -- 1 - exp(-1 / (48000 * 75e-6)), times 2**16
    FRAC  : integer := 8
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    s_valid : in    std_logic; -- at most one sample every 3 clocks
    s_data  : in    signed(15 downto 0);
    m_valid : out   std_logic;
    m_data  : out   signed(15 downto 0)
  );
end entity deemphasis;

architecture rtl of deemphasis is

  constant SW : integer := 16 + FRAC; -- 24 bits of state

  signal s       : signed(SW - 1 downto 0);
  signal err     : signed(SW downto 0); -- a difference needs one more bit
  signal step    : signed(SW + 17 downto 0);
  signal v1      : std_logic;
  signal v2      : std_logic;
  signal v3      : std_logic;
  signal rounded : signed(SW - 1 downto 0);

begin

  -- s always lies between its old value and the input, so it needs no clamp.
  rounded <= shift_right(s + 2 ** (FRAC - 1), FRAC);

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        s       <= (others => '0');
        err     <= (others => '0');
        step    <= (others => '0');
        m_data  <= (others => '0');
        v1      <= '0';
        v2      <= '0';
        v3      <= '0';
        m_valid <= '0';
      else
        err  <= shift_left(resize(s_data, SW + 1), FRAC); -- TODO
        step <= resize(err, SW + 18);                     -- TODO
        if v2 = '1' then
          s <= resize(step, SW);                          -- TODO
        end if;
        m_data  <= rounded(15 downto 0);
        v1      <= s_valid;
        v2      <= v1;
        v3      <= v2;
        m_valid <= v3;
      end if;
    end if;

  end process;

end architecture rtl;
