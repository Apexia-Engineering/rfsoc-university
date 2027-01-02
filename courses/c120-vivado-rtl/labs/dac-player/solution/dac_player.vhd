-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- dac_player: plays words 0 to `last` of a RAM, over and over, without a seam.
-- RFSoC University, 120 module 12 (reference answer).
--
--   enable      1: play. 0: finish the loop that is running, then send zeros
--   last        index of the last word, so the loop is last + 1 words long. Read at each loop start
--   loop_start  one clock, together with word 0 on the output: trigger a capture with it
--
-- The RF-DAC takes a word on every clock once its TREADY is high, and it does not
-- look at TVALID. So "no data" has to mean zeros on TDATA, and the word after the
-- last one has to be word 0, on the very next clock.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity dac_player is
  generic (
    WIDTH        : positive := 32;
    ADDR_WIDTH   : positive := 14;
    READ_LATENCY : positive := 2 -- clocks from ram_addr to ram_data, 2 with the output register
  );
  port (
    aclk          : in    std_logic;
    aresetn       : in    std_logic;
    enable        : in    std_logic;
    last          : in    std_logic_vector(ADDR_WIDTH - 1 downto 0);
    playing       : out   std_logic;
    loop_start    : out   std_logic;
    ram_en        : out   std_logic;
    ram_addr      : out   std_logic_vector(ADDR_WIDTH - 1 downto 0);
    ram_data      : in    std_logic_vector(WIDTH - 1 downto 0);
    m_axis_tdata  : out   std_logic_vector(WIDTH - 1 downto 0);
    m_axis_tvalid : out   std_logic;
    m_axis_tready : in    std_logic
  );
end entity dac_player;

architecture rtl of dac_player is

  signal run        : std_logic;
  signal addr       : unsigned(ADDR_WIDTH - 1 downto 0);
  signal last_q     : unsigned(ADDR_WIDTH - 1 downto 0);
  signal data_here  : std_logic_vector(0 to READ_LATENCY - 1); -- run, delayed until its word arrives
  signal first_here : std_logic_vector(0 to READ_LATENCY - 1);
  signal at_zero    : std_logic;

begin

  playing       <= run;
  ram_en        <= '1'; -- keeps the RAM's output register moving
  ram_addr      <= std_logic_vector(addr);
  m_axis_tvalid <= '1'; -- there is always a word, if only a zero
  at_zero       <= run when addr = 0 else
                   '0';

  process (aclk)
  begin

    if rising_edge(aclk) then
      if run = '0' then
        addr   <= (others => '0');
        last_q <= unsigned(last);
        run    <= enable and m_axis_tready;                      -- low only until the DAC tile has started
      elsif addr = last_q then
        addr   <= (others => '0');                               -- the next clock reads word 0: no clock in between
        last_q <= unsigned(last);
        run    <= enable;
      else
        addr <= addr + 1;
      end if;

      data_here  <= run & data_here(0 to READ_LATENCY - 2);
      first_here <= at_zero & first_here(0 to READ_LATENCY - 2);
      loop_start <= first_here(READ_LATENCY - 1);
      if data_here(READ_LATENCY - 1) = '1' then
        m_axis_tdata <= ram_data;
      else
        m_axis_tdata <= (others => '0');
      end if;

      if aresetn = '0' then
        run          <= '0';
        data_here    <= (others => '0');
        first_here   <= (others => '0');
        m_axis_tdata <= (others => '0');
        loop_start   <= '0';
      end if;
    end if;

  end process;

end architecture rtl;
