-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fm_discriminator: turns I/Q into frequency. A CORDIC finds the phase of each
-- sample with shifts and adds, one step per clock, and the output is how far the
-- phase moved since the last sample. 2**16 is one turn per sample.
-- golden.discriminator() is the model.
-- RFSoC University, F8 module 9.
--
-- Your turn. The first half turn, the angle table and the step counter are done.
--   1. Write one CORDIC step. If y is zero or positive, turn the vector clockwise:
--      x gains y shifted right by i, y loses x shifted right by i, and the angle
--      gains ATAN(i). If y is negative, do the opposite. Both lines use the old x
--      and y.
--   2. The output is how far the phase moved since the last sample, not the phase.
-- golden.cordic_phase() and golden.discriminator() are the model, and
-- `make test BLOCK=disc HDL=vhdl` checks it.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity fm_discriminator is
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    s_valid : in    std_logic; -- at most one sample every 18 clocks
    s_i     : in    signed(15 downto 0);
    s_q     : in    signed(15 downto 0);
    m_valid : out   std_logic;
    m_data  : out   signed(15 downto 0)
  );
end entity fm_discriminator;

architecture rtl of fm_discriminator is

  constant STEPS : integer := 16;
  constant GUARD : integer := 4;              -- extra low bits inside the CORDIC
  constant XW    : integer := 16 + GUARD + 3; -- it stretches the vector by 1.65, and sqrt(2) comes before it
  constant AW    : integer := 16 + GUARD;     -- angle: wraps at one turn, like the phase itself

  type atan_t is array(0 to STEPS - 1) of integer range 0 to 2 ** (AW - 1);

  -- atan(2**-i) as a fraction of a turn, with AW bits.

  constant ATAN : atan_t :=
  (
    0  => 131072,
    1  => 77376,
    2  => 40884,
    3  => 20753,
    4  => 10417,
    5  => 5213,
    6  => 2607,
    7  => 1304,
    8  => 652,
    9  => 326,
    10 => 163,
    11 => 81,
    12 => 41,
    13 => 20,
    14 => 10,
    15 => 5
  );

  signal x          : signed(XW - 1 downto 0);
  signal y          : signed(XW - 1 downto 0);
  signal a          : unsigned(AW - 1 downto 0);
  signal i          : integer range 0 to STEPS - 1;
  signal busy       : std_logic;
  signal done       : std_logic;
  signal at_end     : std_logic; -- the last step is under way
  signal phase      : unsigned(15 downto 0);
  signal last_phase : unsigned(15 downto 0);

begin

  at_end <= '1' when busy = '1' and i = STEPS - 1 else
            '0';
  phase  <= resize(shift_right(a + 2 ** (GUARD - 1), GUARD), 16);

  process (clk)

    variable wide_i : signed(XW - 1 downto 0);
    variable wide_q : signed(XW - 1 downto 0);

  begin

    if rising_edge(clk) then
      if s_valid = '1' then
        -- Turn by 180 degrees if needed, so the vector starts in the right half.
        wide_i := shift_left(resize(s_i, XW), GUARD);
        wide_q := shift_left(resize(s_q, XW), GUARD);
        if s_i(15) = '1' then
          x <= -wide_i;
          y <= -wide_q;
          a <= to_unsigned(2 ** (AW - 1), AW);
        else
          x <= wide_i;
          y <= wide_q;
          a <= (others => '0');
        end if;
      elsif busy = '1' then
        -- Rotate towards y = 0 and add up the angle turned.
        if y(XW - 1) = '0' then
          -- TODO 1: x and y have to turn as well
          a <= a + ATAN(i);
        else
          a <= a - ATAN(i);
        end if;
      end if;

      if rst = '1' then
        i          <= 0;
        busy       <= '0';
        done       <= '0';
        m_valid    <= '0';
        m_data     <= (others => '0');
        last_phase <= (others => '0');
      else
        if s_valid = '1' then
          i    <= 0;
          busy <= '1';
        elsif busy = '1' then
          if i = STEPS - 1 then
            busy <= '0';
          else
            i <= i + 1;
          end if;
        end if;
        done    <= at_end;
        m_valid <= done;
        if done = '1' then
          -- TODO 2: this is the phase, not how far it moved
          m_data     <= signed(phase);
          last_phase <= phase;
        end if;
      end if;
    end if;

  end process;

end architecture rtl;
