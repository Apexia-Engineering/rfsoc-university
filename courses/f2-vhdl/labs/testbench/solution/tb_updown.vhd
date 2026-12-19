-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_updown: a self-checking testbench for updown.
-- RFSoC University, F2 module 13 (reference answer).
--
-- A model of the counter runs next to the design. Every clock, the testbench
-- drives en and up, works out what count must be, and asserts it.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity tb_updown is
end entity tb_updown;

architecture sim of tb_updown is

  constant PERIOD : time := 10 ns;

  signal clk   : std_logic := '0';
  signal rst   : std_logic := '0';
  signal en    : std_logic := '0';
  signal up    : std_logic := '0';
  signal count : unsigned(3 downto 0);
  signal done  : boolean   := false;

begin

  dut : entity work.updown
    port map (
      clk   => clk,
      rst   => rst,
      en    => en,
      up    => up,
      count => count
    );

  clk <= not clk after PERIOD / 2 when not done;

  stimulus : process is

    variable expected : unsigned(3 downto 0);

    -- Drive one clock's inputs, let the edge happen, then check the result.

    procedure step (
      r    : std_logic;
      e    : std_logic;
      u    : std_logic;
      what : string
    ) is
    begin

      wait until falling_edge(clk);
      rst <= r;
      en  <= e;
      up  <= u;
      wait until rising_edge(clk);

      -- The model: the same rules as the specification, written once more.
      if r = '1' then
        expected := (others => '0');
      elsif e = '1' and u = '1' then
        expected := expected + 1;
      elsif e = '1' then
        expected := expected - 1;
      end if;

      wait for 1 ns; -- let count settle after the edge
      assert count = expected
        report what & ": count = " & integer'image(to_integer(count))
               & ", expected " & integer'image(to_integer(expected))
        severity error;

    end procedure step;

  begin

    step('1', '0', '0', "reset");

    for i in 1 to 20 loop                      -- past 15, so the up wrap is checked

      step('0', '1', '1', "count up");

    end loop;

    for i in 1 to 3 loop                       -- en low: hold, whichever way up points

      step('0', '0', '0', "hold, up = 0");
      step('0', '0', '1', "hold, up = 1");

    end loop;

    for i in 1 to 20 loop                      -- past 0, so the down wrap is checked

      step('0', '1', '0', "count down");

    end loop;

    step('1', '1', '1', "reset wins over en");

    report "tb_updown done";
    done <= true;
    wait;

  end process stimulus;

end architecture sim;
