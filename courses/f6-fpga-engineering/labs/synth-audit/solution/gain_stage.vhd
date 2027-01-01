-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- gain_stage: multiply by 1, 2, 4 or 8, clip to 16 bits, and count the clipped samples.
-- RFSoC University, F6 module 7.
-- Reference answer: every case covered, and a counter as wide as its output.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity gain_stage is
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;                    -- synchronous, active high
    valid     : in    std_logic;
    gain      : in    std_logic_vector(1 downto 0); -- 0, 1, 2, 3 means times 1, 2, 4, 8
    x         : in    std_logic_vector(15 downto 0);
    y         : out   std_logic_vector(15 downto 0);
    y_valid   : out   std_logic;
    sat_count : out   std_logic_vector(23 downto 0)
  );
end entity gain_stage;

architecture rtl of gain_stage is

  signal x_q     : signed(15 downto 0);
  signal gain_q  : std_logic_vector(1 downto 0);
  signal valid_q : std_logic;
  signal wide    : signed(18 downto 0);
  signal y_next  : signed(15 downto 0);
  signal clipped : std_logic;
  signal events  : unsigned(23 downto 0);

begin

  -- The gain is a shift. Nineteen bits hold the largest result.
  shift : process (gain_q, x_q)
  begin

    case gain_q is

      when "00" =>

        wide <= resize(x_q, 19);

      when "01" =>

        wide <= shift_left(resize(x_q, 19), 1);

      when "10" =>

        wide <= shift_left(resize(x_q, 19), 2);

      when others =>

        wide <= shift_left(resize(x_q, 19), 3);

    end case;

  end process shift;

  -- Clip to what sixteen bits can hold.
  y_next  <= to_signed(32767, 16) when wide > 32767 else
             to_signed(-32768, 16) when wide < -32768 else
             wide(15 downto 0);
  clipped <= '1' when wide > 32767 or wide < -32768 else
             '0';

  process (clk)
  begin

    if rising_edge(clk) then
      x_q     <= signed(x);
      gain_q  <= gain;
      valid_q <= valid;
      y       <= std_logic_vector(y_next);
      y_valid <= valid_q;
      if valid_q = '1' and clipped = '1' then
        events <= events + 1;
      end if;
      if rst = '1' then
        valid_q <= '0';
        y_valid <= '0';
        events  <= (others => '0');
      end if;
    end if;

  end process;

  sat_count <= std_logic_vector(resize(events, 24));

end architecture rtl;
