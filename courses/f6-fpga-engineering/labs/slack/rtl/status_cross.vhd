-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- status_cross: an overload flag from the 307.2 MHz sample clock, counted in the
-- 100 MHz register clock. RFSoC University, F6 module 8. The two-register
-- synchronizer is correct; what is missing is in the constraints file.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity status_cross is
  port (
    clk_rf  : in    std_logic;                     -- 307.2 MHz
    clk_reg : in    std_logic;                     -- 100 MHz, unrelated
    x       : in    std_logic_vector(15 downto 0); -- magnitude, clk_rf
    events  : out   std_logic_vector(15 downto 0)  -- clk_reg
  );
end entity status_cross;

architecture rtl of status_cross is

  signal over      : std_logic                    := '0';
  signal over_prev : std_logic                    := '0';
  signal hold      : unsigned(5 downto 0)         := (others => '0');
  signal sync      : std_logic_vector(1 downto 0) := (others => '0');
  signal count     : unsigned(15 downto 0)        := (others => '0');

  attribute async_reg         : string;
  attribute async_reg of sync : signal is "true";

begin

  -- Stretch the flag so that the slower clock cannot miss it.
  stretch : process (clk_rf)
  begin

    if rising_edge(clk_rf) then
      if unsigned(x) > 30000 then
        hold <= (others => '1');
      elsif hold /= 0 then
        hold <= hold - 1;
      end if;
      over <= '1' when hold /= 0 else '0';
    end if;

  end process stretch;

  counter : process (clk_reg)
  begin

    if rising_edge(clk_reg) then
      sync      <= sync(0) & over;
      over_prev <= sync(1);
      if sync(1) = '1' and over_prev = '0' then
        count <= count + 1;
      end if;
    end if;

  end process counter;

  events <= std_logic_vector(count);

end architecture rtl;
