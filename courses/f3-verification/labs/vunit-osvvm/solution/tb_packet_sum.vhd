-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_packet_sum: the bench of F3 module 1 again, in VHDL. VUnit brings the source, the sink and
-- the test runner. OSVVM brings the coverage. Reference answer.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

library vunit_lib;
  context vunit_lib.vunit_context;
  context vunit_lib.com_context;
  context vunit_lib.data_types_context;
use vunit_lib.axi_stream_pkg.all;

library osvvm;
use osvvm.randompkg.all;
use osvvm.coveragepkg.all;

entity tb_packet_sum is
  generic (
    RUNNER_CFG    : string;
    GAP_PERCENT   : natural := 0; -- how often the source pauses
    STALL_PERCENT : natural := 0  -- how often the sink stalls
  );
end entity tb_packet_sum;

architecture sim of tb_packet_sum is

  constant PERIOD : time := 10 ns;

  constant SOURCE : axi_stream_master_t := new_axi_stream_master(
                                                                 data_length  => 16,
                                                                 stall_config => new_stall_config(real(GAP_PERCENT) / 100.0, 1, 3)
                                                               );
  constant SINK   : axi_stream_slave_t  := new_axi_stream_slave(
                                                                data_length  => 24,
                                                                stall_config => new_stall_config(real(STALL_PERCENT) / 100.0, 1, 8)
                                                              );

  signal clk     : std_logic := '0';
  signal rst     : std_logic := '1';
  signal s_data  : std_logic_vector(15 downto 0);
  signal s_last  : std_logic;
  signal s_valid : std_logic;
  signal s_ready : std_logic;
  signal m_sum   : std_logic_vector(23 downto 0);
  signal m_valid : std_logic;
  signal m_ready : std_logic;

begin

  clk <= not clk after PERIOD / 2;

  dut : entity work.packet_sum
    port map (
      clk                     => clk,
      rst                     => rst,
      s_data                  => signed(s_data),
      s_last                  => s_last,
      s_valid                 => s_valid,
      s_ready                 => s_ready,
      std_logic_vector(m_sum) => m_sum,
      m_valid                 => m_valid,
      m_ready                 => m_ready
    );

  source_vc : entity vunit_lib.axi_stream_master
    generic map (
      MASTER => SOURCE
    )
    port map (
      aclk   => clk,
      tvalid => s_valid,
      tready => s_ready,
      tdata  => s_data,
      tlast  => s_last
    );

  sink_vc : entity vunit_lib.axi_stream_slave
    generic map (
      SLAVE => SINK
    )
    port map (
      aclk   => clk,
      tvalid => m_valid,
      tready => m_ready,
      tdata  => m_sum
    );

  main : process is

    variable rnd      : randomptype;
    variable expected : queue_t := new_queue;
    variable checks   : natural := 0;
    variable length   : natural;
    variable cov      : coverageidtype;
    variable point    : integer_vector(1 to 2);
    variable packets  : natural := 0;

    -- Queue a packet for the source, and its total for the scoreboard. Returns at once.

    procedure send (
      n  : positive;
      lo : integer;
      hi : integer
    ) is

      variable sample : integer;
      variable total  : integer := 0;
      variable last   : std_logic;

    begin

      for i in 1 to n loop

        sample := rnd.RandInt(lo, hi);
        total  := total + sample;
        last   := '1' when i = n else '0';
        push_axi_stream(net, SOURCE, std_logic_vector(to_signed(sample, 16)), tlast => last);

      end loop;

      push(expected, total);

    end procedure send;

    -- Take every total that is due, compare it, and make sure that nothing follows.

    procedure check_all is

      variable got  : std_logic_vector(23 downto 0);
      variable last : std_logic;

    begin

      while not is_empty(expected) loop

        pop_axi_stream(net, SINK, got, last);
        check_equal(to_integer(signed(got)), pop_integer(expected), "packet " & integer'image(checks));
        checks := checks + 1;

      end loop;

      wait for 20 * PERIOD;
      check_equal(m_valid, '0', "a total too many is waiting at the output");
      check(checks > 0, "nothing was compared");
      info(integer'image(checks) & " totals checked");

    end procedure check_all;

  begin

    test_runner_setup(runner, RUNNER_CFG);
    rnd.InitSeed(rnd'instance_name);

    wait until rising_edge(clk);
    wait until rising_edge(clk);
    rst <= '0';

    while test_suite loop

      if run("simple") then
        send(3, 1, 9);
        send(2, 10, 20);
        send(4, -9, -1);
        check_all;
      elsif run("one_sample_packets") then

        for i in 1 to 40 loop

          send(1, -100, 100);

        end loop;

        check_all;
      elsif run("covered_random") then
        -- The plan: five lengths, each with five kinds of sample. 25 bins, each at least twice.
        cov := NewID("length x samples");
        AddCross(cov, 2,
                 GenBin(1) & GenBin(2, 15, 1) & GenBin(16, 127, 1) & GenBin(128, 255, 1) & GenBin(256),
                 GenBin(0) & GenBin(1) & GenBin(2) & GenBin(3) & GenBin(4));

        while not IsCovered(cov) loop

          point  := GetRandPoint(cov);                                                                  -- a random choice among the bins that still need hits
          length := point(1);

          case point(2) is

            when 0 =>                                                                                   -- every sample at the bottom

              send(length, -32768, -32768);

            when 1 =>                                                                                   -- every sample at the top

              send(length, 32767, 32767);

            when 2 =>                                                                                   -- small

              send(length, -3, 3);

            when 3 =>                                                                                   -- silence

              send(length, 0, 0);

            when others =>                                                                              -- anything

              send(length, -32768, 32767);

          end case;

          ICover(cov, point);
          packets := packets + 1;

        end loop;

        check_all;
        info("coverage closed after " & integer'image(packets) & " packets");
      end if;

    end loop;

    test_runner_cleanup(runner);

  end process main;

  -- A total that never comes would leave pop_axi_stream waiting for ever.
  test_runner_watchdog(runner, 1 ms);

end architecture sim;
