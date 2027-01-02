-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- ssr_phase: the phase accumulator of an NCO that makes L samples per clock. Latency 2.
-- RFSoC University, F4 module 10.
--
-- Lane k of a word holds phase (n L + k) inc. Lane 0 is the oldest and sits in the lowest bits.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity ssr_phase is
  generic (
    L : positive := 8
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    phase_inc : in    unsigned(31 downto 0); -- per sample, not per clock; hold it steady
    out_valid : out   std_logic;
    phase     : out   std_logic_vector(L * 32 - 1 downto 0)
  );
end entity ssr_phase;

architecture rtl of ssr_phase is

  type offsets_t is array(0 to L - 1) of unsigned(31 downto 0);

  signal acc        : unsigned(31 downto 0); -- phase of lane 0
  signal word_phase : unsigned(31 downto 0);
  signal offset     : offsets_t;             -- k * phase_inc
  signal v          : std_logic;

begin

  process (clk)
  begin

    if rising_edge(clk) then
      v         <= in_valid;
      out_valid <= v;
      if in_valid = '1' then
        word_phase <= acc;
        -- TODO: how far does the phase move in one word?
        acc <= acc + phase_inc;
      end if;

      for k in 0 to L - 1 loop

        -- TODO: how far ahead of lane 0 is lane k?
        offset(k)                        <= (others => '0');
        phase(k * 32 + 31 downto k * 32) <= std_logic_vector(word_phase + offset(k));

      end loop;

      if rst = '1' then
        acc       <= (others => '0');
        v         <= '0';
        out_valid <= '0';
      end if;
    end if;

  end process;

end architecture rtl;
