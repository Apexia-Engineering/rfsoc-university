-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- peak8: the largest of eight magnitudes, every clock. RFSoC University, F6 module 8.
-- STARTER: correct, and written as a loop that compares one lane after another.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity peak8 is
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;                      -- synchronous, resets the valid bits only
    in_valid  : in    std_logic;
    x         : in    std_logic_vector(127 downto 0); -- eight signed 16-bit samples, lane 0 in the low bits
    out_valid : out   std_logic;
    peak      : out   std_logic_vector(15 downto 0)   -- unsigned
  );
end entity peak8;

architecture rtl of peak8 is

  type mag_array is array(0 to 7) of unsigned(15 downto 0);

  signal mag      : mag_array;
  signal valid_sr : std_logic_vector(1 downto 0);

begin

  process (clk)

    variable best : unsigned(15 downto 0);

  begin

    if rising_edge(clk) then

      for i in mag'range loop

        mag(i) <= unsigned(abs(signed(x(16 * i + 15 downto 16 * i))));

      end loop;

      best := mag(0);

      for i in 1 to 7 loop

        if mag(i) > best then
          best := mag(i);
        end if;

      end loop;

      peak <= std_logic_vector(best);

      valid_sr <= valid_sr(0) & in_valid;
      if rst = '1' then
        valid_sr <= (others => '0');
      end if;
    end if;

  end process;

  out_valid <= valid_sr(1);

end architecture rtl;
