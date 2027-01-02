-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- marker_count: the counter in labs/tile-align with a four-lane word, small enough to draw.
-- RFSoC University, 201 module 3. tools/check_waves.py simulates this file to prove the answer to
-- the marker-count timing puzzle.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity marker_count is
  port (
    clk      : in    std_logic;
    rst      : in    std_logic;
    sysref   : in    std_logic;
    marker   : in    std_logic_vector(3 downto 0);
    clock_no : out   std_logic_vector(3 downto 0);
    count    : out   std_logic_vector(3 downto 0);
    lane     : out   std_logic_vector(1 downto 0)
  );
end entity marker_count;

architecture rtl of marker_count is

  signal running : unsigned(3 downto 0);
  signal this    : unsigned(3 downto 0);

begin

  this     <= (others => '0') when sysref = '1' else
              running;
  clock_no <= std_logic_vector(this);

  measure : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        running <= (others => '0');
        count   <= (others => '0');
        lane    <= (others => '0');
      else
        running <= this + 1;
        if unsigned(marker) /= 0 then
          count <= std_logic_vector(this);

          for i in marker'range loop

            if marker(i) = '1' then
              lane <= std_logic_vector(to_unsigned(i, 2));
            end if;

          end loop;

        end if;
      end if;
    end if;

  end process measure;

end architecture rtl;
