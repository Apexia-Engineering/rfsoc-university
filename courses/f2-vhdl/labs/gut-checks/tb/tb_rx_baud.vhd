-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_rx_baud: how far may the sender's bit time be from CLKS_PER_BIT clocks?
-- F2 module 17. For each error it sends BYTES random bytes back to back and
-- counts how many arrive, then prints the range where every one did.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.math_real.all;
use std.textio.all;

entity tb_rx_baud is
  generic (
    CPB   : positive := 16;
    BYTES : positive := 100
  );
end entity tb_rx_baud;

architecture sim of tb_rx_baud is

  constant PERIOD : time := 10 ns;

  type bytes_t is array (0 to BYTES - 1) of std_logic_vector(7 downto 0);

  signal clk   : std_logic := '0';
  signal rst   : std_logic := '1';
  signal rx    : std_logic := '1';
  signal sent  : bytes_t;                      -- every byte of this pass, in order
  signal data  : std_logic_vector(7 downto 0);
  signal valid : std_logic;
  signal good  : natural   := 0; -- bytes received so far, all of them right
  signal clear : boolean   := false;
  signal done  : boolean   := false;

begin

  dut : entity work.uart_rx
    generic map (
      CLKS_PER_BIT => CPB
    )
    port map (
      clk       => clk,
      rst       => rst,
      rx        => rx,
      data      => data,
      valid     => valid,
      frame_err => open
    );

  clk <= not clk after PERIOD / 2 when not done;

  count_good : process (clk)
  begin

    if rising_edge(clk) then
      if clear then
        good <= 0;
      elsif valid = '1' and good < BYTES and data = sent(good) then
        good <= good + 1;
      end if;
    end if;

  end process count_good;

  sweep : process is

    variable seed1   : positive := 17;
    variable seed2   : positive := 2026;
    variable r       : real;
    variable byte    : std_logic_vector(7 downto 0);
    variable bit_t   : time;
    variable slowest : integer  := -1;
    variable fastest : integer  := 1;
    variable quarter : integer;

  begin

    for direction in 0 to 1 loop

      for step in 0 to 32 loop -- a quarter of a percent each

        quarter := step when direction = 0 else -step;
        bit_t   := CPB * PERIOD * (1.0 + real(quarter) / 400.0);
        rst     <= '1';
        clear   <= true;
        rx      <= '1';
        wait for 3.3 * PERIOD;
        rst     <= '0';
        clear   <= false;
        wait for 2 * CPB * PERIOD;

        for n in sent'range loop

          uniform(seed1, seed2, r);
          byte    := std_logic_vector(to_unsigned(integer(floor(r * 256.0)), 8));
          sent(n) <= byte;
          rx      <= '0';
          wait for bit_t;

          for i in 0 to 7 loop

            rx <= byte(i);
            wait for bit_t;

          end loop;

          rx <= '1';
          wait for bit_t;

        end loop;

        wait for 2 * CPB * PERIOD;
        exit when good /= BYTES;
        if direction = 0 then
          slowest := quarter;
        else
          fastest := quarter;
        end if;

      end loop;

    end loop;

    write(output, "CLKS_PER_BIT = " & justify(to_string(CPB), right, 3) & ": every byte arrives with bits up to "
      & to_string(real(slowest) / 4.0, 2) & " % too long or " & to_string(real(-fastest) / 4.0, 2) & " % too short"
      & LF);
    done <= true;
    wait;

  end process sweep;

end architecture sim;
