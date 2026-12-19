-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- uart_echo: sends back every byte it receives. The top level of the F2
-- capstone: uart_rx, the fifo_sync from module 16 and uart_tx, wired together.
-- RFSoC University, F2 module 17. Given.
--
-- The FIFO matters: the receiver finishes a byte in the middle of its stop
-- bit, but the transmitter needs a whole frame. If the far end sends slightly
-- faster than this clock thinks, bytes pile up, and the FIFO holds them.

library ieee;
use ieee.std_logic_1164.all;

entity uart_echo is
  generic (
    CLKS_PER_BIT : positive := 868 -- 100 MHz, 115200 baud
  );
  port (
    clk : in    std_logic;
    rst : in    std_logic;
    rx  : in    std_logic;
    tx  : out   std_logic;
    led : out   std_logic -- toggles once per byte received
  );
end entity uart_echo;

architecture structural of uart_echo is

  signal rx_data   : std_logic_vector(7 downto 0);
  signal rx_valid  : std_logic;
  signal fifo_dout : std_logic_vector(7 downto 0);
  signal empty     : std_logic;
  signal tx_busy   : std_logic;
  signal tx_start  : std_logic;
  signal led_q     : std_logic;

begin

  receiver : entity work.uart_rx
    generic map (
      CLKS_PER_BIT => CLKS_PER_BIT
    )
    port map (
      clk       => clk,
      rst       => rst,
      rx        => rx,
      data      => rx_data,
      valid     => rx_valid,
      frame_err => open
    );

  buffer_fifo : entity work.fifo_sync
    generic map (
      WIDTH => 8,
      DEPTH => 16
    )
    port map (
      clk   => clk,
      rst   => rst,
      wr    => rx_valid,
      din   => rx_data,
      rd    => tx_start,
      dout  => fifo_dout,
      full  => open,
      empty => empty
    );

  -- Start a byte whenever one is waiting and the transmitter is free. busy
  -- rises the cycle after start, so start is high for exactly one cycle.
  tx_start <= not empty and not tx_busy;

  transmitter : entity work.uart_tx
    generic map (
      CLKS_PER_BIT => CLKS_PER_BIT
    )
    port map (
      clk   => clk,
      rst   => rst,
      data  => fifo_dout,
      start => tx_start,
      busy  => tx_busy,
      tx    => tx
    );

  activity : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        led_q <= '0';
      elsif rx_valid = '1' then
        led_q <= not led_q;
      end if;
    end if;

  end process activity;

  led <= led_q;

end architecture structural;
