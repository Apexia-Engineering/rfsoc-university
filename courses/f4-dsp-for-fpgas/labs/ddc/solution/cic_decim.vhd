-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- cic_decim: 6 integrators, keep every 8th value, 6 combs, round. One rail.
-- RFSoC University, F4 module 11.
--
-- Latency is 13 clocks, from the last sample of a group of 8 to the output it completes.
-- Every register is 36 bits, 18 in plus 18 of growth. The integrators wrap, on purpose: the combs
-- take differences, and differences of wrapped numbers come out right as long as the answer fits.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity cic_decim is
  generic (
    N      : positive := 6;
    R      : positive := 8;
    GROWTH : positive := 18 -- N * log2(R)
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    x         : in    signed(17 downto 0); -- Q1.17
    out_valid : out   std_logic;
    y         : out   signed(17 downto 0)  -- Q1.17
  );
end entity cic_decim;

architecture rtl of cic_decim is

  constant W    : positive               := 18 + GROWTH;
  constant HALF : signed(W - 1 downto 0) := to_signed(2 ** (GROWTH - 1), W);

  type stages_t is array(0 to N - 1) of signed(W - 1 downto 0);

  signal acc   : stages_t;                 -- integrators, updated at the input rate
  signal dly   : stages_t;                 -- comb delays, updated at the output rate
  signal dif   : stages_t;                 -- comb outputs
  signal iv    : std_logic_vector(1 to N); -- iv(k): integrator k-1 has just updated
  signal cv    : std_logic_vector(1 to N); -- cv(k): comb k-1 has just updated
  signal count : natural range 0 to R - 1 := 0;
  signal take  : std_logic;                -- this integrator output is the 8th

begin

  take <= '1' when iv(N) = '1' and count = R - 1 else
          '0';

  process (clk)
  begin

    if rising_edge(clk) then
      -- integrators: each one adds the value the one before it produced for the same sample
      iv <= in_valid & iv(1 to N - 1);
      if in_valid = '1' then
        acc(0) <= acc(0) + x;
      end if;

      for k in 1 to N - 1 loop

        if iv(k) = '1' then
          acc(k) <= acc(k) + acc(k - 1);
        end if;

      end loop;

      if iv(N) = '1' then
        count <= (count + 1) mod R;
      end if;

      -- combs: this value minus the one before it
      cv <= take & cv(1 to N - 1);
      if take = '1' then
        dly(0) <= acc(N - 1);
        dif(0) <= acc(N - 1) - dly(0);
      end if;

      for k in 1 to N - 1 loop

        if cv(k) = '1' then
          dly(k) <= dif(k - 1);
          dif(k) <= dif(k - 1) - dly(k);
        end if;

      end loop;

      -- drop the growth: the gain of 8^6 = 2^18 comes out as a shift
      out_valid <= cv(N);
      y         <= resize(shift_right(dif(N - 1) + HALF, GROWTH), 18);

      if rst = '1' then
        acc       <= (others => (others => '0'));
        dly       <= (others => (others => '0'));
        iv        <= (others => '0');
        cv        <= (others => '0');
        count     <= 0;
        out_valid <= '0';
      end if;
    end if;

  end process;

end architecture rtl;
