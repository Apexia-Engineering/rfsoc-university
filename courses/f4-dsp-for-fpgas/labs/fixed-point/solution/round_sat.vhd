-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- round_sat: drop SHIFT bits with convergent rounding (an exact half goes to the
-- even neighbour), then clamp to OUT_W bits. RFSoC University, F4 module 1
-- (reference answer). One clock of latency.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity round_sat is
  generic (
    IN_W  : positive := 16;
    SHIFT : positive := 4;
    OUT_W : positive := 8
  );
  port (
    clk  : in    std_logic;
    din  : in    signed(IN_W - 1 downto 0);
    dout : out   signed(OUT_W - 1 downto 0);
    ovf  : out   std_logic -- this sample was clamped
  );
end entity round_sat;

architecture rtl of round_sat is

  constant Q_W  : positive              := IN_W - SHIFT + 1; -- one bit more, because rounding up can carry
  constant HALF : signed(IN_W downto 0) := shift_left(to_signed(1, IN_W + 1), SHIFT - 1);

  signal q    : signed(Q_W - 1 downto 0);
  signal fits : std_logic;

begin

  rounding : process (all)

    variable sum : signed(IN_W downto 0);

  begin

    sum := resize(din, IN_W + 1) + HALF;
    q   <= sum(IN_W downto SHIFT);

    if unsigned(din(SHIFT - 1 downto 0)) = unsigned(HALF(SHIFT - 1 downto 0)) then
      q(0) <= '0'; -- half way: clear the last bit, so the result is even
    end if;

  end process rounding;

  -- The value fits if every bit above the output's sign bit is a copy of it.
  fits <= (and q(Q_W - 1 downto OUT_W - 1)) or not (or q(Q_W - 1 downto OUT_W - 1));

  process (clk)
  begin

    if rising_edge(clk) then
      ovf <= not fits;
      if fits = '1' then
        dout <= q(OUT_W - 1 downto 0);
      else -- 0111...1 or 1000...0
        dout            <= (others => not q(Q_W - 1));
        dout(OUT_W - 1) <= q(Q_W - 1);
      end if;
    end if;

  end process;

end architecture rtl;
