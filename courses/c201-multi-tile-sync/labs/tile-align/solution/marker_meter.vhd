-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Measure one tile's latency: how many clocks after PL SYSREF does the sample that the
-- analog SYSREF marked come out of the FIFO, and in which lane of the word is it?

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity marker_meter is
  generic (
    LANES : positive := 8
  );
  port (
    clk         : in    std_logic;
    rst         : in    std_logic;
    sysref_rise : in    std_logic;
    marker      : in    std_logic_vector(LANES - 1 downto 0);
    count       : out   std_logic_vector(7 downto 0);
    lane        : out   std_logic_vector(3 downto 0);
    done        : out   std_logic
  );
end entity marker_meter;

architecture rtl of marker_meter is

  signal running : unsigned(7 downto 0) := (others => '0');
  signal now     : unsigned(7 downto 0);

begin

  -- The clock that carries SYSREF is clock 0.
  now <= (others => '0') when sysref_rise = '1' else
         running;

  measure : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        running <= (others => '0');
        count   <= (others => '0');
        lane    <= (others => '0');
        done    <= '0';
      else
        running <= now + 1;
        if unsigned(marker) /= 0 then
          count <= std_logic_vector(now);
          done  <= '1';

          for i in marker'range loop

            if marker(i) = '1' then
              lane <= std_logic_vector(to_unsigned(i, 4));
            end if;

          end loop;

        end if;
      end if;
    end if;

  end process measure;

end architecture rtl;
