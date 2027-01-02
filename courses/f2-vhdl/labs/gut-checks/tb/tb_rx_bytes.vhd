-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_rx_bytes: sends six test bytes to uart_rx and prints what arrives.
-- F2 module 17, gut check.

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;

entity tb_rx_bytes is
end entity tb_rx_bytes;

architecture sim of tb_rx_bytes is

  constant CPB : positive := 16;

  type bytes_t is array(natural range <>) of std_logic_vector(7 downto 0);

  constant BYTES : bytes_t := (x"00", x"FF", x"A5", x"5A", x"3C", x"81");

  signal clk       : std_logic := '0';
  signal rst       : std_logic := '1';
  signal rx        : std_logic := '1';
  signal data      : std_logic_vector(7 downto 0);
  signal valid     : std_logic;
  signal frame_err : std_logic;
  signal sent      : std_logic_vector(7 downto 0);
  signal done      : boolean   := false;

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
      frame_err => frame_err
    );

  clk <= not clk after 5 ns when not done;
  rst <= '0' after 32 ns;

  sender : process is
  begin

    wait for 100 ns;

    for n in BYTES'range loop

      sent <= BYTES(n);
      rx   <= '0';
      wait for CPB * 10 ns;

      for i in 0 to 7 loop

        rx <= BYTES(n)(i); -- LSB first
        wait for CPB * 10 ns;

      end loop;

      rx <= '1';
      wait for 2 * CPB * 10 ns;

    end loop;

    done <= true;
    wait;

  end process sender;

  receiver : process is
  begin

    wait until rising_edge(clk) and (valid = '1' or frame_err = '1');
    write(output, "sent " & to_hstring(sent) & "   received " & to_hstring(data) & "   frame_err " & to_string(frame_err)
          & LF);

  end process receiver;

end architecture sim;
