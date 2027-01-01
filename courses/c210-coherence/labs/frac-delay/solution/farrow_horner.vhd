-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Horner's rule for the Farrow structure: y = (((b4 mu + b3) mu + b2) mu + b1) mu + b0.
--
-- in_b holds b0 in the low 24 bits, b1 in the next 24, and so on (Q5.19). mu is Q0.16, from -0.5
-- to just under 0.5. Each step is acc = b(p) + round(acc * mu / 2**16), rounding half up. At the
-- end, drop the 4 extra fraction bits (half up) and clamp to 16 bits.
--
-- mu and the branches change on every sample. Each step is registered, so a step that is s clocks
-- down the line needs the mu and the b(p) that are s clocks old. Any latency is fine, as long as
-- out_valid marks the right output.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.farrow_pkg.all;

entity farrow_horner is
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    in_b      : in    std_logic_vector((FARROW_P + 1) * 24 - 1 downto 0);
    in_mu     : in    signed(15 downto 0);
    out_valid : out   std_logic;
    out_y     : out   signed(15 downto 0)
  );
end entity farrow_horner;

architecture rtl of farrow_horner is

  function last_step (
    acc : signed(23 downto 0)
  ) return signed is

    variable r : signed(23 downto 0);

  begin

    r := shift_right(acc + 8, 4);

    if r > 32767 then
      return to_signed(32767, 16);
    elsif r < -32768 then
      return to_signed(-32768, 16);
    else
      return resize(r, 16);
    end if;

  end function last_step;

  type acc_t is array(0 to FARROW_P) of signed(23 downto 0);

  type mu_t is array(0 to 2 * FARROW_P) of signed(15 downto 0);

  type b_t is array(0 to 2 * FARROW_P) of std_logic_vector(in_b'range);

  type product_t is array(1 to FARROW_P) of signed(39 downto 0);

  signal acc     : acc_t                                   := (others => (others => '0'));
  signal product : product_t                               := (others => (others => '0'));
  signal mu      : mu_t                                    := (others => (others => '0'));
  signal b       : b_t                                     := (others => (others => '0'));
  signal valid   : std_logic_vector(2 * FARROW_P downto 0) := (others => '0');

begin

  main : process (clk)

    variable lower : signed(23 downto 0);

  begin

    if rising_edge(clk) then
      -- delay lines: mu(s) and b(s) are s clocks older than mu(0) and b(0)
      mu <= in_mu & mu(0 to 2 * FARROW_P - 1);
      b  <= in_b & b(0 to 2 * FARROW_P - 1);

      acc(0) <= signed(in_b(24 * FARROW_P + 23 downto 24 * FARROW_P));

      for s in 1 to FARROW_P loop

        -- two clocks per step: multiply, then add
        product(s) <= acc(s - 1) * mu(2 * s - 2);
        lower      := signed(b(2 * s - 1)(24 * (FARROW_P - s) + 23 downto 24 * (FARROW_P - s)));
        acc(s)     <= lower + resize(shift_right(product(s) + 32768, 16), 24);

      end loop;

      out_y     <= last_step(acc(FARROW_P));
      valid     <= valid(2 * FARROW_P - 1 downto 0) & in_valid;
      out_valid <= valid(2 * FARROW_P);

      if rst = '1' then
        valid     <= (others => '0');
        out_valid <= '0';
      end if;
    end if;

  end process main;

end architecture rtl;
