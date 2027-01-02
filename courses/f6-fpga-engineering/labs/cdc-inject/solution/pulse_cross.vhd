-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- pulse_cross: every one-cycle src_pulse becomes one one-cycle dst_pulse,
-- whichever clock is faster. RFSoC University, F6 module 9 (reference answer).
--
-- The pulse flips a level, the level crosses, and an edge detector on the far
-- side turns each flip back into a pulse. Leave at least two dst_clk periods
-- plus one src_clk period between source pulses.

library ieee;
use ieee.std_logic_1164.all;

entity pulse_cross is
  generic (
    WINDOW_PS : natural := 0
  );
  port (
    src_clk   : in    std_logic;
    src_pulse : in    std_logic;
    dst_clk   : in    std_logic;
    dst_pulse : out   std_logic
  );
end entity pulse_cross;

architecture rtl of pulse_cross is

  signal toggle : std_logic_vector(0 downto 0) := "0";
  signal seen   : std_logic_vector(0 downto 0);
  signal seen_d : std_logic                    := '0';

begin

  process (src_clk)
  begin

    if rising_edge(src_clk) then
      if src_pulse = '1' then
        toggle <= not toggle;
      end if;
    end if;

  end process;

  sync : entity work.sync_bits
    generic map (
      WINDOW_PS => WINDOW_PS
    )
    port map (
      clk => dst_clk,
      d   => toggle,
      q   => seen
    );

  process (dst_clk)
  begin

    if rising_edge(dst_clk) then
      seen_d <= seen(0);
    end if;

  end process;

  dst_pulse <= seen(0) xor seen_d;

end architecture rtl;
