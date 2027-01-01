-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A stand-in for an ADC. Each beat holds four 16-bit samples, oldest in the lowest
-- bits, and the samples count up, so a missing one is easy to spot.
-- One beat comes every gap + 1 clocks. Like a converter it has no tready: if nobody
-- takes a beat, it is gone.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity sample_gen is
  port (
    aclk          : in    std_logic;
    enable        : in    std_logic;  -- '0' also sets the count back to 0
    gap           : in    std_logic_vector(7 downto 0);
    m_axis_tdata  : out   std_logic_vector(63 downto 0);
    m_axis_tvalid : out   std_logic
  );
end entity sample_gen;

architecture rtl of sample_gen is

  signal beat      : unsigned(13 downto 0);
  signal wait_left : unsigned(7 downto 0);

begin

  generate_samples : process (aclk)
  begin

    if rising_edge(aclk) then
      if enable = '0' then
        beat          <= (others => '0');
        wait_left     <= (others => '0');
        m_axis_tvalid <= '0';
      elsif wait_left /= 0 then
        wait_left     <= wait_left - 1;
        m_axis_tvalid <= '0';
      else
        wait_left     <= unsigned(gap);
        m_axis_tvalid <= '1';
        beat          <= beat + 1;

        for i in 0 to 3 loop

          m_axis_tdata(16 * i + 15 downto 16 * i) <= std_logic_vector(beat & to_unsigned(i, 2));

        end loop;

      end if;
    end if;

  end process generate_samples;

end architecture rtl;
