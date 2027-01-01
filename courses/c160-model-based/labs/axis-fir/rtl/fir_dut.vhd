-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A stand-in for a filter that HDL Coder generated: same port names, same rules.
--   clk_enable freezes every register, valid ones too.
--   validOut follows validIn by five enabled clocks. Nothing outside needs to know the five.
--
-- 16 taps, symmetric, sfix16_En15 in and out, rounded half to even and saturated.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity fir_dut is
  port (
    clk        : in    std_logic;
    reset      : in    std_logic;                     -- asynchronous, active high
    clk_enable : in    std_logic;
    datain     : in    std_logic_vector(15 downto 0);
    validin    : in    std_logic;
    ce_out     : out   std_logic;
    dataout    : out   std_logic_vector(15 downto 0);
    validout   : out   std_logic
  );
end entity fir_dut;

architecture rtl of fir_dut is

  type coeff_t is array(0 to 7) of integer range -32768 to 32767;

  type tap_t is array(0 to 15) of signed(15 downto 0);

  type pair_t is array(0 to 7) of signed(16 downto 0);

  type prod_t is array(0 to 7) of signed(32 downto 0);

  constant H : coeff_t := (78, -30, -390, -817, -273, 2259, 6231, 9325);

  signal tap  : tap_t;
  signal pair : pair_t;
  signal prod : prod_t;
  signal sum  : signed(35 downto 0);
  signal v    : std_logic_vector(3 downto 0);

  -- Round half to even at bit 15, then saturate to 16 bits.

  function round_sat (
    s : signed(35 downto 0)
  ) return std_logic_vector is

    variable r : signed(20 downto 0);

  begin

    r := s(35 downto 15);

    if (s(14) = '1' and (s(13 downto 0) /= 0 or s(15) = '1')) then
      r := r + 1;
    end if;

    if (r > 32767) then
      r := to_signed(32767, 21);
    elsif (r < -32768) then
      r := to_signed(-32768, 21);
    end if;

    return std_logic_vector(r(15 downto 0));

  end function round_sat;

begin

  ce_out <= clk_enable;

  filter : process (clk, reset) is

    variable total : signed(35 downto 0);

  begin

    if (reset = '1') then
      tap      <= (others => (others => '0'));
      pair     <= (others => (others => '0'));
      prod     <= (others => (others => '0'));
      sum      <= (others => '0');
      v        <= (others => '0');
      dataout  <= (others => '0');
      validout <= '0';
    elsif rising_edge(clk) then
      if (clk_enable = '1') then
        if (validin = '1') then
          tap <= signed(datain) & tap(0 to 14);
        end if;
        total := (others => '0');

        for i in 0 to 7 loop

          pair(i) <= resize(tap(i), 17) + resize(tap(15 - i), 17);
          prod(i) <= pair(i) * to_signed(h(i), 16);
          total   := total + resize(prod(i), 36);

        end loop;

        sum      <= total;
        dataout  <= round_sat(sum);
        v        <= v(2 downto 0) & validin;
        validout <= v(3);
      end if;
    end if;

  end process filter;

end architecture rtl;
