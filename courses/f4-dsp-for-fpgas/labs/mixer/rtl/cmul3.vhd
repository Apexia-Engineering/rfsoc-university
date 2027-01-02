-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- cmul3: the same product as cmul4, with three multipliers, latency 4.
-- RFSoC University, F4 module 7.
--
--   k1 = bi * (ai + aq)
--   k2 = ai * (bq - bi)
--   k3 = aq * (bi + bq)
--   pi = k1 - k3        pq = k1 + k2

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity cmul3 is
  generic (
    A_W : positive := 16;
    B_W : positive := 18
  );
  port (
    clk       : in    std_logic;
    in_valid  : in    std_logic;
    ai        : in    signed(A_W - 1 downto 0);
    aq        : in    signed(A_W - 1 downto 0);
    bi        : in    signed(B_W - 1 downto 0);
    bq        : in    signed(B_W - 1 downto 0);
    out_valid : out   std_logic;
    pi        : out   signed(A_W + B_W downto 0);
    pq        : out   signed(A_W + B_W downto 0)
  );
end entity cmul3;

architecture rtl of cmul3 is

  constant M_W : positive := A_W + B_W + 1; -- each product has one input a bit wider

  signal ai_r,  aq_r  : signed(A_W - 1 downto 0);
  signal ai_rr, aq_rr : signed(A_W - 1 downto 0);
  signal bi_r,  bq_r  : signed(B_W - 1 downto 0);
  signal bi_rr        : signed(B_W - 1 downto 0);
  signal a_sum        : signed(A_W downto 0); -- pre-adders: one bit wider than their inputs
  signal b_dif, b_sum : signed(B_W downto 0);
  signal k1,    k2    : signed(M_W - 1 downto 0);
  signal k3           : signed(M_W - 1 downto 0);
  signal v            : std_logic_vector(3 downto 0) := (others => '0');

begin

  process (clk)
  begin

    if rising_edge(clk) then
      v     <= v(2 downto 0) & in_valid;
      ai_r  <= ai;                                             -- clock 1: input registers
      aq_r  <= aq;
      bi_r  <= bi;
      bq_r  <= bq;
      a_sum <= resize(ai_r, A_W + 1) + resize(aq_r, A_W + 1);  -- clock 2: pre-adders
      b_dif <= resize(bq_r, B_W + 1) - resize(bi_r, B_W + 1);
      b_sum <= resize(bi_r, B_W + 1) + resize(bq_r, B_W + 1);
      ai_rr <= ai_r;                                           -- the other factor waits one clock too
      aq_rr <= aq_r;
      bi_rr <= bi_r;
      -- TODO clock 3: the three products from the header. Every factor you need is
      -- already registered above, in the clock where it belongs.
      k1 <= (others => '0');
      k2 <= (others => '0');
      k3 <= (others => '0');
      -- TODO clock 4: pi and pq from k1, k2 and k3.
      pi <= (others => '0');
      pq <= (others => '0');
    end if;

  end process;

  out_valid <= v(3);

end architecture rtl;
