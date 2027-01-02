-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- level_trigger: high when any of the LANES complex samples of a clock is stronger than a level.
-- RFSoC University, 120 module 13 (reference answer).
--
--   size of a sample   |I| + |Q|, 17 bits: no multiplier, and within 3 dB of the true magnitude
--   out_trig           any size in the clock > level
--   out_valid          in_valid, delayed as much as out_trig is
--
-- The largest of eight sizes is above the level exactly when one of the eight is, so
-- the chain of comparisons was never needed: every lane compares for itself, and the
-- eight answers are ORed. What is left is cut into one small step per clock:
--
--   1 register    2 magnitudes    3 sum    4 compare    5 OR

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

  type mag_t is array(0 to LANES - 1) of unsigned(15 downto 0);

  type size_t is array(0 to LANES - 1) of unsigned(16 downto 0);

  signal data    : std_logic_vector(32 * LANES - 1 downto 0);
  signal mag_i   : mag_t;
  signal mag_q   : mag_t;
  signal size    : size_t;
  signal above   : std_logic_vector(LANES - 1 downto 0);
  signal level_q : unsigned(16 downto 0);                  -- a copy next to the comparators
  signal valid   : std_logic_vector(3 downto 0) := "0000";

begin

  process (aclk)
  begin

    if rising_edge(aclk) then
      data    <= in_data;
      level_q <= unsigned(level);

      for n in 0 to LANES - 1 loop

        mag_i(n) <= magnitude(data(32 * n + 15 downto 32 * n));
        mag_q(n) <= magnitude(data(32 * n + 31 downto 32 * n + 16));
        size(n)  <= ('0' & mag_i(n)) + ('0' & mag_q(n));
        above(n) <= '0';
        if size(n) > level_q then
          above(n) <= '1';
        end if;

      end loop;

      valid     <= valid(2 downto 0) & in_valid;
      out_valid <= valid(3);
      out_trig  <= '0';
      if unsigned(above) /= 0 then
        out_trig <= valid(3);
      end if;
    end if;

  end process;

end architecture rtl;
