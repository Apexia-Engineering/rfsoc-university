-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_fifo: a VUnit testbench for fifo_sync, with OSVVM for random stimulus.
-- RFSoC University, F2 module 16 (reference answer).
--
-- Each `if run("name")` block is one test case. VUnit runs every test case in
-- a fresh simulation, once for each configuration in run.py.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

library vunit_lib;
  context vunit_lib.vunit_context;
  context vunit_lib.data_types_context;

library osvvm;
use osvvm.randompkg.all;

entity tb_fifo is
  generic (
    RUNNER_CFG : string;
    DEPTH      : positive := 16
  );
end entity tb_fifo;

architecture sim of tb_fifo is

  constant WIDTH  : positive := 8;
  constant PERIOD : time     := 10 ns;

  signal clk   : std_logic                            := '0';
  signal rst   : std_logic                            := '1';
  signal wr    : std_logic                            := '0';
  signal rd    : std_logic                            := '0';
  signal din   : std_logic_vector(WIDTH - 1 downto 0) := (others => '0');
  signal dout  : std_logic_vector(WIDTH - 1 downto 0);
  signal full  : std_logic;
  signal empty : std_logic;

begin

  dut : entity work.fifo_sync
    generic map (
      WIDTH => WIDTH,
      DEPTH => DEPTH
    )
    port map (
      clk   => clk,
      rst   => rst,
      wr    => wr,
      din   => din,
      rd    => rd,
      dout  => dout,
      full  => full,
      empty => empty
    );

  clk <= not clk after PERIOD / 2;

  main : process is

    variable rnd      : randomptype;
    variable expected : queue_t := new_queue; -- what the FIFO must hold, in order
    variable word     : std_logic_vector(WIDTH - 1 downto 0);
    variable n_reads  : natural;

    -- Drive one clock's inputs, let the edge happen, and let the outputs settle.

    procedure cycle (
      w : std_logic;
      r : std_logic;
      d : natural := 0
    ) is
    begin

      wait until falling_edge(clk);
      wr  <= w;
      rd  <= r;
      din <= std_logic_vector(to_unsigned(d, WIDTH));
      wait until rising_edge(clk);
      wait for 1 ns;

    end procedure cycle;

  begin

    test_runner_setup(runner, RUNNER_CFG);
    rnd.InitSeed(rnd'instance_name);

    while test_suite loop

      -- Reset for one edge.

      cycle('0', '0');
      wait until falling_edge(clk);
      rst <= '0';

      if run("starts_empty") then
        check_equal(empty, '1', "empty after reset");
        check_equal(full, '0', "full after reset");
      elsif run("keeps_order") then

        for i in 1 to DEPTH loop

          cycle('1', '0', i);

        end loop;

        cycle('0', '0');
        check_equal(full, '1', "full after DEPTH writes");

        for i in 1 to DEPTH loop

          check_equal(to_integer(unsigned(dout)), i, "word " & integer'image(i));
          cycle('0', '1');

        end loop;

        cycle('0', '0');
        check_equal(empty, '1', "empty after DEPTH reads");
      elsif run("random_traffic") then
        n_reads := 0;

        for i in 1 to 2000 loop

          wait until falling_edge(clk);
          wr  <= '1' when rnd.RandInt(0, 99) < 55 else '0';
          rd  <= '1' when rnd.RandInt(0, 99) < 50 else '0';
          din <= rnd.RandSlv(WIDTH);
          wait for 1 ns;
          -- Before the edge: a read takes dout now, a write adds din at the back.
          if rd = '1' and empty = '0' then
            word    := pop(expected);
            check_equal(dout, word, "read " & integer'image(n_reads));
            n_reads := n_reads + 1;
          end if;
          if wr = '1' and full = '0' then
            push(expected, din);
          end if;
          wait until rising_edge(clk);

        end loop;

        check(n_reads > 500, "random traffic read at least 500 words");
      elsif run("ignores_overflow") then

        for i in 1 to DEPTH loop

          cycle('1', '0', i);

        end loop;

        -- Written while full: this word must be dropped.

        cycle('1', '0', 255);
        cycle('0', '0');

        for i in 1 to DEPTH loop

          check_equal(to_integer(unsigned(dout)), i, "word " & integer'image(i) & " after the extra write");
          cycle('0', '1');

        end loop;

        cycle('0', '0');
        check_equal(empty, '1', "the extra word was never stored");
      end if;

    end loop;

    test_runner_cleanup(runner);

  end process main;

  test_runner_watchdog(runner, 1 ms);

end architecture sim;
