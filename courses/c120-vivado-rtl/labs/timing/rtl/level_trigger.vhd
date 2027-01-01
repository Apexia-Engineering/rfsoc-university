-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- level_trigger: high when any of the LANES complex samples of a clock is stronger than a level.
-- RFSoC University, 120 module 13 (your turn: this version is right, and too slow).
--
--   size of a sample   |I| + |Q|, 17 bits: no multiplier, and within 3 dB of the true magnitude
--   out_trig           largest size in the clock > level
--   out_valid          in_valid, delayed as much as out_trig is
--
-- Everything happens between one input register and one output register. Keep the
-- behaviour and the ports, and cut the path. Any latency is fine as long as
-- out_valid has the same.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity level_trigger is
  generic (
    LANES : positive := 8 -- a power of two
  );
  port (
    aclk      : in    std_logic;
    in_data   : in    std_logic_vector(32 * LANES - 1 downto 0); -- {Q, I} per sample, oldest in the low bits
    in_valid  : in    std_logic;
    level     : in    std_logic_vector(16 downto 0);             -- steady: it changes only while nobody listens
    out_valid : out   std_logic;
    out_trig  : out   std_logic
  );
end entity level_trigger;

architecture rtl of level_trigger is

  -- |x|. -32768 gives 32768, which fits unsigned

  function magnitude (
    x : std_logic_vector(15 downto 0)
  ) return unsigned is
  begin

    return unsigned(abs(signed(x)));

  end function magnitude;

  signal data    : std_logic_vector(32 * LANES - 1 downto 0);
  signal valid   : std_logic := '0';
  signal largest : unsigned(16 downto 0);

begin

  process (data)

    variable size : unsigned(16 downto 0);
    variable best : unsigned(16 downto 0);

  begin

    best := (others => '0');

    for n in 0 to LANES - 1 loop

      size := ('0' & magnitude(data(32 * n + 15 downto 32 * n)))
              + ('0' & magnitude(data(32 * n + 31 downto 32 * n + 16)));

      if size > best then
        best := size;
      end if;

    end loop;

    largest <= best;

  end process;

  process (aclk)
  begin

    if rising_edge(aclk) then
      data      <= in_data;
      valid     <= in_valid;
      out_valid <= valid;
      out_trig  <= '0';
      if largest > unsigned(level) then
        out_trig <= valid;
      end if;
    end if;

  end process;

end architecture rtl;
