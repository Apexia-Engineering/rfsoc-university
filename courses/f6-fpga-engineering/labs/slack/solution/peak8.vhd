-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- peak8: the largest of eight magnitudes, every clock. RFSoC University, F6 module 8.
-- Reference answer: a tree, one comparison deep between registers.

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

  type mag_array is array(natural range <>) of unsigned(15 downto 0);

  signal mag      : mag_array(0 to 7);
  signal four     : mag_array(0 to 3);
  signal two      : mag_array(0 to 1);
  signal valid_sr : std_logic_vector(3 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then

      for i in mag'range loop

        mag(i) <= unsigned(abs(signed(x(16 * i + 15 downto 16 * i))));

      end loop;

      for i in four'range loop

        four(i) <= maximum(mag(2 * i), mag(2 * i + 1));

      end loop;

      for i in two'range loop

        two(i) <= maximum(four(2 * i), four(2 * i + 1));

      end loop;

      peak <= std_logic_vector(maximum(two(0), two(1)));

      valid_sr <= valid_sr(2 downto 0) & in_valid;
      if rst = '1' then
        valid_sr <= (others => '0');
      end if;
    end if;

  end process;

  out_valid <= valid_sr(3);

end architecture rtl;
