-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Delay a stream of LANES samples per clock by 0 to 31 samples. Lane 0 is the oldest sample.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity sample_delay is
  generic (
    LANES  : positive := 8;
    SAMP_W : positive := 16
  );
  port (
    clk    : in    std_logic;
    amount : in    std_logic_vector(4 downto 0);
    din    : in    std_logic_vector(LANES * SAMP_W - 1 downto 0);
    dout   : out   std_logic_vector(LANES * SAMP_W - 1 downto 0)
  );
end entity sample_delay;

architecture rtl of sample_delay is

  constant WORD_W : positive := LANES * SAMP_W;
  constant OLD    : positive := (31 + LANES - 1) / LANES; -- words of history for 31 samples

  signal hist : std_logic_vector((OLD + 1) * WORD_W - 1 downto 0) := (others => '0');

begin

  -- The newest word sits at the top, so a bigger shift from the top reaches older samples.
  move : process (clk)
  begin

    if rising_edge(clk) then
      hist <= din & hist(hist'high downto WORD_W);
      dout <= std_logic_vector(resize(shift_right(unsigned(hist), (OLD * LANES - to_integer(unsigned(amount))) * SAMP_W), WORD_W));
    end if;

  end process move;

end architecture rtl;
