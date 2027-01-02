-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- bit_align: find where each byte starts in a deserialized stream.
-- RFSoC University, F6 module 12. Your job: one line, marked below.
--
-- While train is high the far end repeats TRAINING. The output is an 8-bit window
-- onto the last 16 bits; each time it does not read TRAINING, the window moves one
-- bit, and after eight words in a row that do, aligned goes high. The window stays
-- where it is once train falls.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity bit_align is
  generic (
    TRAINING : std_logic_vector(7 downto 0) := "00101100" -- all eight rotations differ
  );
  port (
    clk       : in    std_logic;
    train     : in    std_logic;
    in_valid  : in    std_logic;
    in_word   : in    std_logic_vector(7 downto 0); -- first bit received in bit 0
    out_valid : out   std_logic;
    out_word  : out   std_logic_vector(7 downto 0);
    aligned   : out   std_logic
  );
end entity bit_align;

architecture rtl of bit_align is

  signal older     : std_logic_vector(7 downto 0) := (others => '0');
  signal slip      : unsigned(2 downto 0)         := "000";
  signal good      : unsigned(2 downto 0)         := "000";
  signal both      : unsigned(15 downto 0);
  signal window    : std_logic_vector(7 downto 0);
  signal valid_r   : std_logic                    := '0';
  signal word_r    : std_logic_vector(7 downto 0) := (others => '0');
  signal aligned_r : std_logic                    := '0';

begin

  both      <= unsigned(in_word) & unsigned(older);
  window    <= std_logic_vector(resize(shift_right(both, to_integer(slip)), 8));
  out_valid <= valid_r;
  out_word  <= word_r;
  aligned   <= aligned_r;

  process (clk)
  begin

    if rising_edge(clk) then
      valid_r <= in_valid;
      if in_valid = '1' then
        older  <= in_word;
        word_r <= window;
        if train = '1' then
          if window /= TRAINING then
            -- move the window one bit
            good      <= "000";
            aligned_r <= '0';
          elsif good /= 7 then
            good <= good + 1;
          else
            aligned_r <= '1';
          end if;
        end if;
      end if;
    end if;

  end process;

end architecture rtl;
