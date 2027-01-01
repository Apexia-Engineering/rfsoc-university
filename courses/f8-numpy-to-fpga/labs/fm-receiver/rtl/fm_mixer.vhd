-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fm_mixer: moves the wanted station to 0 Hz. A 32-bit phase register steps by
-- INC on every sample and wraps, and its top 10 bits look up a sine table.
-- golden.mixer() is the model. Given complete: read it before you write the rest.
-- RFSoC University, F8 module 9.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.hex_pkg.all;

entity fm_mixer is
  generic (
    INC       : std_logic_vector(31 downto 0) := x"DEAAAAAB"; -- -250 kHz at 1.92 MSPS
    SINE_FILE : string                        := "tables/sine.hex"
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    s_valid : in    std_logic;
    s_i     : in    signed(15 downto 0);
    s_q     : in    signed(15 downto 0);
    m_valid : out   std_logic;
    m_i     : out   signed(15 downto 0);
    m_q     : out   signed(15 downto 0)
  );
end entity fm_mixer;

architecture rtl of fm_mixer is

  constant SINE : word_array_t(0 to 1023) := read_hex(SINE_FILE, 1024);

  signal phase : unsigned(31 downto 0);
  signal s     : signed(15 downto 0);
  signal c     : signed(15 downto 0);
  signal i1    : signed(15 downto 0);
  signal q1    : signed(15 downto 0);
  signal re    : signed(32 downto 0); -- two 32-bit products added: 33 bits
  signal im    : signed(32 downto 0);
  signal v1    : std_logic;
  signal v2    : std_logic;

  function round_clamp (
    v : signed(32 downto 0)
  ) return signed is

    variable r : signed(32 downto 0);

  begin

    r := shift_right(v + 16384, 15); -- a product of two 15-bit fractions has 30 of them

    if r > 32767 then
      return to_signed(32767, 16);
    elsif r < -32768 then
      return to_signed(-32768, 16);
    else
      return r(15 downto 0);
    end if;

  end function round_clamp;

begin

  process (clk)

    variable addr : unsigned(9 downto 0);

  begin

    if rising_edge(clk) then
      -- 1. Look up sine and cosine for this sample. Cosine is a quarter turn ahead.
      if s_valid = '1' then
        addr := phase(31 downto 22);
        s    <= SINE(to_integer(addr));
        c    <= SINE(to_integer(addr + 256));
        i1   <= s_i;
        q1   <= s_q;
      end if;
      -- 2. Complex multiply.
      re <= resize(i1 * c, 33) - resize(q1 * s, 33);
      im <= resize(i1 * s, 33) + resize(q1 * c, 33);
      -- 3. Round and clamp.
      m_i <= round_clamp(re);
      m_q <= round_clamp(im);

      if rst = '1' then
        phase   <= (others => '0');
        v1      <= '0';
        v2      <= '0';
        m_valid <= '0';
      else
        if s_valid = '1' then
          phase <= phase + unsigned(INC);
        end if;
        v1      <= s_valid;
        v2      <= v1;
        m_valid <= v2;
      end if;
    end if;

  end process;

end architecture rtl;
