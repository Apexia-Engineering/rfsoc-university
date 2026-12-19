-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- uart_rx: receives 8N1 serial bytes by oversampling the line.
-- RFSoC University, F2 module 17 (reference answer).
--
-- The line has no clock, so the receiver times each bit with its own clock:
--   1. wait in idle for the line to fall: a start bit is beginning;
--   2. wait half a bit and look again: still low means a real start bit,
--      high means it was a glitch, so go back to idle;
--   3. eight times: wait one whole bit, then sample a data bit (LSB first),
--      so every sample lands in the middle of its bit;
--   4. wait one more bit and sample the stop bit: high means the byte is
--      good (valid), low means a framing error.

library ieee;
use ieee.std_logic_1164.all;

entity uart_rx is
  generic (
    CLKS_PER_BIT : positive := 868
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;                    -- synchronous, active high
    rx        : in    std_logic;                    -- the serial line, from outside
    data      : out   std_logic_vector(7 downto 0); -- the last byte received
    valid     : out   std_logic;                    -- '1' for one cycle per good byte
    frame_err : out   std_logic                     -- '1' for one cycle if the stop bit was low
  );
end entity uart_rx;

architecture rtl of uart_rx is

  type state_t is (idle, start_bit, data_bits, stop_bit);

  signal rx_meta : std_logic := '1'; -- two flip-flops bring rx into this clock domain
  signal rx_sync : std_logic := '1';

  signal state   : state_t;
  signal clks    : natural range 0 to CLKS_PER_BIT - 1; -- clocks left to wait
  signal bit_idx : natural range 0 to 7;
  signal shreg   : std_logic_vector(7 downto 0);

begin

  synchronizer : process (clk)
  begin

    if rising_edge(clk) then
      rx_meta <= rx;
      rx_sync <= rx_meta;
    end if;

  end process synchronizer;

  receiver : process (clk)
  begin

    if rising_edge(clk) then
      valid     <= '0';
      frame_err <= '0';

      if rst = '1' then
        state <= idle;
      else

        case state is

          when idle =>

            if rx_sync = '0' then
              clks  <= CLKS_PER_BIT / 2 - 1;        -- to the middle of the start bit
              state <= start_bit;
            end if;

          when start_bit =>

            if clks /= 0 then
              clks <= clks - 1;
            elsif rx_sync = '0' then
              bit_idx <= 0;
              clks    <= CLKS_PER_BIT - 1;
              state   <= data_bits;
            else
              state <= idle;                        -- the line went back high: a glitch, not a start bit
            end if;

          when data_bits =>

            if clks /= 0 then
              clks <= clks - 1;
            else
              shreg <= rx_sync & shreg(7 downto 1); -- LSB arrives first
              clks  <= CLKS_PER_BIT - 1;
              if bit_idx = 7 then
                state <= stop_bit;
              else
                bit_idx <= bit_idx + 1;
              end if;
            end if;

          when stop_bit =>

            if clks /= 0 then
              clks <= clks - 1;
            else
              if rx_sync = '1' then
                data  <= shreg;
                valid <= '1';
              else
                frame_err <= '1';
              end if;
              state <= idle;
            end if;

        end case;

      end if;
    end if;

  end process receiver;

end architecture rtl;
