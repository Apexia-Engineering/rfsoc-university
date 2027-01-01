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
        running   <= '0';
        filled    <= '0';
        triggered <= '0';
        done      <= '0';
        count     <= 0;
        wr_addr   <= (others => '0');
      elsif done = '0' then
        -- This version starts to record when the trigger comes, so it shows what happened
        -- after the event and nothing of what led up to it. Your job is to change that:
        --   1. Record from the moment it is armed (running, above), round and round.
        --   2. Ignore triggers until TRIG_POS samples are in memory (filled, count).
        --   3. At the trigger, work out how many more samples to take, and stop after them,
        --      so that the sample that matched ends up at rd_addr = TRIG_POS.
        if running = '0' then
          running <= hit;
        else
          wr_addr <= wr_addr + 1;
          if wr_addr = DEPTH - 1 then
            running <= '0';
            done    <= '1';
          end if;
        end if;
      end if;
    end if;

  end process control;

end architecture rtl;
