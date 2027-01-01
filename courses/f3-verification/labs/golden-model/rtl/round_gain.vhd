-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- round_gain: multiplies a stream of samples by a gain. RFSoC University, F3 module 2.
--
--   in_data and out_data are Q1.15: 16 bits, where 32768 would be 1.0.
--   gain is Q2.14: 16 bits, where 16384 is 1.0, so it runs from -2 to just under +2.
--   The exact product is rounded to the nearest 16-bit step. A product exactly halfway
--   between two steps goes up, towards plus infinity.
--   Results that do not fit are clipped to -32768 or 32767.
--   out_data and out_valid follow in_data and in_valid two clocks later.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity round_gain is
  port (
    clk       : in    std_logic;
    rst       : in    std_logic; -- synchronous, active high: empties the pipeline
    in_data   : in    signed(15 downto 0);
    gain      : in    signed(15 downto 0);
    in_valid  : in    std_logic;
    out_data  : out   signed(15 downto 0);
    out_valid : out   std_logic
  );
end entity round_gain;

architecture rtl of round_gain is

  signal product : signed(31 downto 0); -- exact
  signal nudged  : signed(32 downto 0); -- plus half an output step
  signal scaled  : signed(18 downto 0); -- 14 bits dropped, not clipped yet
  signal valid_1 : std_logic;

begin

  nudged <= resize(product, 33) + 8192;
  scaled <= nudged(32 downto 14);

  process (clk)
  begin

    if rising_edge(clk) then
      product <= in_data * gain;
      if scaled > 32767 then
        out_data <= to_signed(32767, 16);
      elsif scaled < -32768 then
        out_data <= to_signed(-32768, 16);
      else
        out_data <= scaled(15 downto 0);
      end if;
      if rst = '1' then
        valid_1   <= '0';
        out_valid <= '0';
      else
        valid_1   <= in_valid;
        out_valid <= valid_1;
      end if;
    end if;

  end process;

end architecture rtl;
