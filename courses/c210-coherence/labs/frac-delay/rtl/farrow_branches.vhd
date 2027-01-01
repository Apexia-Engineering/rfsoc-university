-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The FARROW_P + 1 fixed filters of a Farrow structure, in transposed form, on one real stream.
--
-- branch p is FARROW_C(p) filtering the samples, kept with 4 extra fraction bits (Q5.19, 24 bits)
-- and packed with branch 0 in the low bits. mu travels with its sample: out_mu belongs to the
-- same output sample as out_b. Latency is 3 clocks.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.farrow_pkg.all;

entity farrow_branches is
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    in_x      : in    signed(15 downto 0);
    in_mu     : in    signed(15 downto 0);
    out_valid : out   std_logic;
    out_b     : out   std_logic_vector((FARROW_P + 1) * 24 - 1 downto 0);
    out_mu    : out   signed(15 downto 0)
  );
end entity farrow_branches;

architecture rtl of farrow_branches is

  type sums_t is array(0 to FARROW_N) of signed(37 downto 0);

  type branches_t is array(0 to FARROW_P) of sums_t;

  signal product : branches_t                   := (others => (others => (others => '0')));
  signal sum     : branches_t                   := (others => (others => (others => '0')));
  signal mu1     : signed(15 downto 0)          := (others => '0');
  signal mu2     : signed(15 downto 0)          := (others => '0');
  signal valid   : std_logic_vector(1 downto 0) := "00";

begin

  main : process (clk)
  begin

    if rising_edge(clk) then
      if in_valid = '1' then
        mu1 <= in_mu;

        for p in 0 to FARROW_P loop

          for k in 0 to FARROW_N - 1 loop

            product(p)(k) <= resize(in_x * to_signed(FARROW_C(p, k), 18), 38);

          end loop;

        end loop;

      end if;

      -- Transposed form: tap k adds its product to what tap k + 1 had one sample ago.
      if valid(0) = '1' then
        mu2 <= mu1;

        for p in 0 to FARROW_P loop

          for k in 0 to FARROW_N - 1 loop

            sum(p)(k) <= product(p)(k) + sum(p)(k + 1);        -- sum(p)(FARROW_N) stays 0

          end loop;

        end loop;

      end if;

      -- 16 fraction bits in the taps, 4 kept: drop 12, rounding half up
      for p in 0 to FARROW_P loop

        out_b(24 * p + 23 downto 24 * p) <= std_logic_vector(resize(shift_right(sum(p)(0) + 2048, 12), 24));

      end loop;

      out_mu    <= mu2;
      valid     <= valid(0) & in_valid;
      out_valid <= valid(1);

      if rst = '1' then
        valid     <= "00";
        out_valid <= '0';
        product   <= (others => (others => (others => '0')));
        sum       <= (others => (others => (others => '0')));
      end if;
    end if;

  end process main;

end architecture rtl;
