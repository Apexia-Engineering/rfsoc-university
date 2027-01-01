-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The core of every embedded logic analyzer: a memory that records all the time,
-- and a trigger that tells it when to stop.
--   arm         one clock high starts a new capture
--   TRIG_POS    how many samples from before the trigger to keep
--   trigger     the probe, masked with trig_mask, equals trig_value
-- When done is high, rd_addr 0 is the oldest sample, and the sample that matched
-- is at rd_addr = TRIG_POS. rd_data follows rd_addr one clock later.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity mini_ila is
  generic (
    WIDTH      : positive := 16;
    DEPTH_LOG2 : positive := 6;  -- 2^6 = 64 samples
    TRIG_POS   : natural  := 16
  );
  port (
    clk        : in    std_logic;
    rst        : in    std_logic;
    probe      : in    std_logic_vector(WIDTH - 1 downto 0);
    trig_value : in    std_logic_vector(WIDTH - 1 downto 0);
    trig_mask  : in    std_logic_vector(WIDTH - 1 downto 0);
    arm        : in    std_logic;
    done       : out   std_logic;
    rd_addr    : in    std_logic_vector(DEPTH_LOG2 - 1 downto 0);
    rd_data    : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity mini_ila;

architecture rtl of mini_ila is

  constant DEPTH : positive := 2 ** DEPTH_LOG2;

  type mem_t is array(0 to DEPTH - 1) of std_logic_vector(WIDTH - 1 downto 0);

  signal mem       : mem_t;
  signal wr_addr   : unsigned(DEPTH_LOG2 - 1 downto 0);  -- goes round and round; always the oldest sample
  signal count     : natural range 0 to DEPTH;
  signal running   : std_logic;
  signal filled    : std_logic;
  signal triggered : std_logic;
  signal hit       : std_logic;

begin

  hit <= '1' when ((probe xor trig_value) and trig_mask) = (WIDTH - 1 downto 0 => '0') else
         '0';

  memory : process (clk)
  begin

    if rising_edge(clk) then
      if running = '1' then
        mem(to_integer(wr_addr)) <= probe;
      end if;
      rd_data <= mem(to_integer(wr_addr + unsigned(rd_addr)));
    end if;

  end process memory;

  control : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        running   <= '0';
        filled    <= '0';
        triggered <= '0';
        done      <= '0';
        wr_addr   <= (others => '0');
        count     <= 0;
      elsif arm = '1' then
        running   <= '1';
        filled    <= '1' when TRIG_POS = 0 else '0';
        triggered <= '0';
        done      <= '0';
        count     <= 0;
      elsif running = '1' then
        wr_addr <= wr_addr + 1;
        if filled = '0' then                           -- ignore triggers until the past is full
          count <= count + 1;
          if count = TRIG_POS - 1 then
            filled <= '1';
          end if;
        elsif triggered = '0' then
          triggered <= hit;
          count     <= DEPTH - TRIG_POS - 1;
          if hit = '1' and TRIG_POS = DEPTH - 1 then
            running <= '0';
            done    <= '1';
          end if;
        else                                           -- record the rest, then stop
          count <= count - 1;
          if count = 1 then
            running <= '0';
            done    <= '1';
          end if;
        end if;
      end if;
    end if;

  end process control;

end architecture rtl;
