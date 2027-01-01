-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- axis_fir: an 8-tap low-pass filter on an AXI4-Stream. RFSoC University, F3 module 8.
--
--   1. y[n] = h[0] x[n] + h[1] x[n-1] + ... + h[7] x[n-7], with samples and taps in Q1.15 and
--      h = -1024, -1536, 4608, 14336, 14336, 4608, -1536, -1024.
--   2. The exact sum is rounded to 16 bits, ties going up, and clipped to -32768 or 32767.
--   3. One beat comes out for each beat that goes in, with the same tlast. The filter does not
--      start afresh at a packet boundary.
--   4. Gaps and backpressure change when results come out, never what they are.
--   5. Both sides follow the AXI4-Stream rules. With nobody waiting, one beat moves per clock.
--   6. A reset clears the filter's memory, so the next sample sees seven zeros before it.
--
-- It is written to be read, not to be fast: all eight products are added in one clock.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity axis_fir is
  port (
    clk      : in    std_logic;
    rst      : in    std_logic; -- synchronous, active high
    s_tdata  : in    signed(15 downto 0);
    s_tlast  : in    std_logic;
    s_tvalid : in    std_logic;
    s_tready : out   std_logic;
    m_tdata  : out   signed(15 downto 0);
    m_tlast  : out   std_logic;
    m_tvalid : out   std_logic;
    m_tready : in    std_logic
  );
end entity axis_fir;

architecture rtl of axis_fir is

  type taps_t is array (0 to 7) of integer range -32768 to 32767;

  constant H : taps_t := (-1024, -1536, 4608, 14336, 14336, 4608, -1536, -1024);

  type samples_t is array (0 to 7) of signed(15 downto 0);

  signal x       : samples_t; -- x(0) is the newest sample
  signal x_valid : std_logic;
  signal x_last  : std_logic;
  signal move    : std_logic; -- the pipeline advances on this clock

begin

  move     <= not m_tvalid or m_tready;
  s_tready <= move;

  process (clk)

    variable sum  : signed(34 downto 0); -- 32 bits for a product and 3 more for eight of them
    variable half : signed(34 downto 0);

  begin

    if rising_edge(clk) then
      if rst = '1' then
        x_valid  <= '0';
        m_tvalid <= '0';
        x        <= (others => (others => '0'));
      elsif move = '1' then
        x_valid <= s_tvalid;
        x_last  <= s_tlast;
        if s_tvalid = '1' then
          x <= s_tdata & x(0 to 6);
        end if;

        sum := (others => '0');

        for k in 0 to 7 loop

          sum := sum + resize(x(k) * to_signed(H(k), 16), 35);

        end loop;

        half := sum + 16384;

        m_tvalid <= x_valid;
        m_tlast  <= x_last;
        if half > 1073741823 then
          m_tdata <= to_signed(32767, 16);
        elsif half < -1073741824 then
          m_tdata <= to_signed(-32768, 16);
        else
          m_tdata <= half(30 downto 15);
        end if;
      end if;
    end if;

  end process;

end architecture rtl;
