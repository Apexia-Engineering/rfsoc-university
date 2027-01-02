-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- cmul4: (ai + j aq)(bi + j bq) with four multipliers, full precision, latency 3.
-- RFSoC University, F4 module 7.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity cmul4 is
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
end entity cmul4;

architecture rtl of cmul4 is

  constant M_W : positive := A_W + B_W; -- one full product
  constant P_W : positive := M_W + 1;   -- the sum of two

  signal ai_r, aq_r : signed(A_W - 1 downto 0);
  signal bi_r, bq_r : signed(B_W - 1 downto 0);
  signal m_ii, m_qq : signed(M_W - 1 downto 0);
  signal m_iq, m_qi : signed(M_W - 1 downto 0);
  signal v          : std_logic_vector(2 downto 0) := (others => '0');

begin

  process (clk)
  begin

    if rising_edge(clk) then
      v    <= v(1 downto 0) & in_valid;
      ai_r <= ai;                                    -- clock 1: input registers
      aq_r <= aq;
      bi_r <= bi;
      bq_r <= bq;
      m_ii <= ai_r * bi_r;                           -- clock 2: products
      m_qq <= aq_r * bq_r;
      m_iq <= ai_r * bq_r;
      m_qi <= aq_r * bi_r;
      pi   <= resize(m_ii, P_W) - resize(m_qq, P_W); -- clock 3: sums, one bit wider
      pq   <= resize(m_iq, P_W) + resize(m_qi, P_W);
    end if;

  end process;

  out_valid <= v(2);

end architecture rtl;
