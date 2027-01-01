-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- nco: cosine and sine from a 32-bit phase accumulator and a quarter-wave table. Latency 3.
-- RFSoC University, F4 module 11.
--
-- Sample n gets phase n * phase_inc, so the first valid sample after reset gets phase 0.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity nco is
  generic (
    TABLE_FILE : string := "../mem/sine_quarter.mem" -- path from tests/, where the simulator runs
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    phase_inc : in    unsigned(31 downto 0);
    out_valid : out   std_logic;
    cosine    : out   signed(17 downto 0);
    sine      : out   signed(17 downto 0)
  );
end entity nco;

architecture rtl of nco is

  type rom_t is array(0 to 1023) of signed(17 downto 0);

  impure function read_table return rom_t is

    file     f    : text open read_mode is TABLE_FILE;
    variable l    : line;
    variable word : std_logic_vector(19 downto 0);
    variable rom  : rom_t;

  begin

    for k in rom_t'range loop

      readline(f, l);
      hread(l, word);
      rom(k) := signed(word(17 downto 0));

    end loop;

    return rom;

  end function read_table;

  signal rom : rom_t := read_table; -- sin of (i + 1/2) / 4096 turns: one quarter of a wave

  signal phase    : unsigned(31 downto 0);
  signal addr     : unsigned(11 downto 0) := (others => '0'); -- quadrant, then place in the quadrant
  signal quadrant : unsigned(1 downto 0);
  signal a, b     : signed(17 downto 0);                      -- sine and cosine inside the quadrant
  signal v        : std_logic_vector(2 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      v <= v(1 downto 0) & in_valid;
      -- clock 1: take the phase for this sample, step to the next
      if in_valid = '1' then
        addr  <= phase(31 downto 20);
        phase <= phase + phase_inc;
      end if;
      -- clock 2: two reads of one table, forwards and backwards
      a        <= rom(to_integer(addr(9 downto 0)));
      b        <= rom(to_integer(not addr(9 downto 0)));
      quadrant <= addr(11 downto 10);
      -- clock 3: put the quadrant back
      case to_integer(quadrant) is

        when 0 =>

          sine   <= a;
          cosine <= b;

        when 1 =>

          sine   <= b;
          cosine <= -a;

        when 2 =>

          sine   <= -a;
          cosine <= -b;

        when others =>

          sine   <= -b;
          cosine <= a;

      end case;

      if rst = '1' then
        phase <= (others => '0');
        v     <= (others => '0');
      end if;
    end if;

  end process;

  out_valid <= v(2);

end architecture rtl;
