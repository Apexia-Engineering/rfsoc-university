-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- sync_bits: WIDTH separate synchronizers of STAGES flip-flops each.
-- RFSoC University, F6 module 9. Given.
--
-- Safe for one bit, for bits that have nothing to do with each other, and for
-- a Gray-coded count. Not safe for any other bus: module 9 shows why.

library ieee;
use ieee.std_logic_1164.all;

entity sync_bits is
  generic (
    WIDTH     : positive := 1;
    STAGES    : positive := 2;
    WINDOW_PS : natural  := 0;
    SEED      : positive := 1
  );
  port (
    clk : in    std_logic;
    d   : in    std_logic_vector(WIDTH - 1 downto 0);
    q   : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity sync_bits;

architecture rtl of sync_bits is

  type stage_t is array(1 to STAGES) of std_logic_vector(WIDTH - 1 downto 0);

  signal stage : stage_t := (others => (others => '0'));

  attribute async_reg : string;
  attribute async_reg of stage : signal is "TRUE";

begin

  first : entity work.meta_ff
    generic map (
      WIDTH     => WIDTH,
      WINDOW_PS => WINDOW_PS,
      SEED      => SEED
    )
    port map (
      clk => clk,
      d   => d,
      q   => stage(1)
    );

  gen_stage : for k in 2 to STAGES generate

    process (clk)
    begin

      if rising_edge(clk) then
        stage(k) <= stage(k - 1);
      end if;

    end process;

  end generate gen_stage;

  q <= stage(STAGES);

end architecture rtl;
