-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- smooth3: y[n] = floor((x[n] + 2 x[n-1] + x[n-2]) / 4), signed 8-bit samples.
-- Valid/ready on both sides, one clock of latency, one sample per clock.
-- RFSoC University, F8 module 4.
--
-- Your turn. This filter compiles and has two bugs in it. One is a math bug and
-- one is a streaming bug. Do not hunt through the code yet: run
-- `make test HDL=vhdl`, look at the eight numbers, and decide from them what is
-- wrong.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity smooth3 is
  port (
    clk     : in    std_logic;
    rst     : in    std_logic; -- synchronous, active high
    s_valid : in    std_logic;
    s_ready : out   std_logic;
    s_data  : in    signed(7 downto 0);
    m_valid : out   std_logic;
    m_ready : in    std_logic;
    m_data  : out   signed(7 downto 0)
  );
end entity smooth3;

architecture rtl of smooth3 is

  signal d1  : signed(7 downto 0); -- the previous sample
  signal d2  : signed(7 downto 0); -- the one before
  signal sum : signed(9 downto 0);
  signal y   : signed(9 downto 0);

begin

  -- Widen first, then do arithmetic: the sum lies between -512 and +508,
  -- which needs exactly 10 signed bits.
  sum <= resize(s_data, 10) + shift_left(resize(d1, 10), 1) + resize(d2, 10);
  y   <= sum / 4;

  s_ready <= m_ready or not m_valid;

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        d1      <= (others => '0');
        d2      <= (others => '0');
        m_valid <= '0';
        m_data  <= (others => '0');
      elsif s_ready = '1' then
        d1      <= s_data;
        d2      <= d1;
        m_data  <= y(7 downto 0);
        m_valid <= s_valid;
      end if;
    end if;

  end process;

end architecture rtl;
