-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- uart_tx: sends one byte as 8N1 serial: a start bit, 8 data bits LSB
-- first, a stop bit. RFSoC University, F2 module 17. Given.
--
-- CLKS_PER_BIT is the clock frequency divided by the baud rate:
-- 100 MHz / 115200 baud = 868.

library ieee;
use ieee.std_logic_1164.all;

entity uart_tx is
  generic (
    CLKS_PER_BIT : positive := 868
  );
  port (
    clk   : in    std_logic;
    rst   : in    std_logic;                    -- synchronous, active high
    data  : in    std_logic_vector(7 downto 0); -- the byte to send
    start : in    std_logic;                    -- send data; ignored while busy
    busy  : out   std_logic;                    -- '1' from start until the stop bit ends
    tx    : out   std_logic                     -- the serial line; idles high
  );
end entity uart_tx;

architecture rtl of uart_tx is

  type state_t is (idle, start_bit, data_bits, stop_bit);

  signal state   : state_t;
  signal clks    : natural range 0 to CLKS_PER_BIT - 1; -- clocks left in this bit
  signal bit_idx : natural range 0 to 7;                -- next data bit to send
  signal shreg   : std_logic_vector(7 downto 0);        -- the byte, LSB first

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        state <= idle;
        tx    <= '1';
      else

        case state is

          when idle =>

            tx <= '1';
            if start = '1' then
              shreg <= data;
              tx    <= '0';                       -- the start bit begins now
              clks  <= CLKS_PER_BIT - 1;
              state <= start_bit;
            end if;

          when start_bit =>

            if clks /= 0 then
              clks <= clks - 1;
            else
              tx      <= shreg(0);
              shreg   <= '0' & shreg(7 downto 1);
              bit_idx <= 0;
              clks    <= CLKS_PER_BIT - 1;
              state   <= data_bits;
            end if;

          when data_bits =>

            if clks /= 0 then
              clks <= clks - 1;
            elsif bit_idx /= 7 then
              tx      <= shreg(0);
              shreg   <= '0' & shreg(7 downto 1);
              bit_idx <= bit_idx + 1;
              clks    <= CLKS_PER_BIT - 1;
            else
              tx    <= '1';                       -- the stop bit
              clks  <= CLKS_PER_BIT - 1;
              state <= stop_bit;
            end if;

          when stop_bit =>

            if clks /= 0 then
              clks <= clks - 1;
            else
              state <= idle;
            end if;

        end case;

      end if;
    end if;

  end process;

  busy <= '0' when state = idle else
          '1';

end architecture rtl;
