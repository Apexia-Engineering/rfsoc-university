-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- i2c_master: one I2C step at a time. RFSoC University, F6 module 10. Given.
--
-- Give it a command while ready is high: START, WRITE a byte, READ a byte, STOP.
-- A START while the bus is already yours is a repeated start. Every bit takes four
-- quarters of QUARTER clocks: change SDA, release SCL, hold SCL high, pull SCL low.
--
-- scl_low and sda_low never drive a 1. They pull the wire low or let go of it, and
-- the resistor on the board does the rest:
--     scl <= '0' when scl_low = '1' else 'Z';

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity i2c_master is
  generic (
    QUARTER : positive := 250 -- 100 MHz / (4 x 100 kHz)
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    valid   : in    std_logic;
    ready   : out   std_logic;
    cmd     : in    std_logic_vector(1 downto 0); -- 0 START, 1 WRITE, 2 READ, 3 STOP
    din     : in    std_logic_vector(7 downto 0); -- byte to write
    last    : in    std_logic;                    -- READ: answer with NACK, this is the last byte
    dout    : out   std_logic_vector(7 downto 0); -- byte read, valid when ready rises
    nack    : out   std_logic;                    -- WRITE: nobody acknowledged
    scl_in  : in    std_logic;                    -- the pins, as they really are
    sda_in  : in    std_logic;
    scl_low : out   std_logic;
    sda_low : out   std_logic
  );
end entity i2c_master;

architecture rtl of i2c_master is

  type op_t is (op_start, op_write, op_read, op_stop);

  signal op       : op_t;
  signal scl_sync : std_logic_vector(1 downto 0);
  signal sda_sync : std_logic_vector(1 downto 0);
  signal timer    : natural range 0 to QUARTER - 1;
  signal phase    : natural range 0 to 3;
  signal bits     : natural range 0 to 9; -- bits left, 9 for a byte and its acknowledge
  signal tx       : std_logic_vector(8 downto 0);
  signal rx       : std_logic_vector(8 downto 0);
  signal busy     : std_logic;

  attribute async_reg : string;
  attribute async_reg of scl_sync : signal is "TRUE";
  attribute async_reg of sda_sync : signal is "TRUE";

begin

  ready <= not busy;
  dout  <= rx(8 downto 1);
  nack  <= rx(0);

  process (clk)
  begin

    if rising_edge(clk) then
      scl_sync <= scl_sync(0) & scl_in;
      sda_sync <= sda_sync(0) & sda_in;

      if rst = '1' then
        busy    <= '0';
        scl_low <= '0';
        sda_low <= '0';
        timer   <= 0;
        phase   <= 0;
        bits    <= 0;
        op      <= op_start;
        tx      <= (others => '1');
        rx      <= (others => '1');
      elsif busy = '0' then
        if valid = '1' then
          busy  <= '1';
          timer <= 0;
          phase <= 0;
          bits  <= 1;
          tx    <= (others => '1');

          case cmd is

            when "00" =>

              op <= op_start;

            when "01" =>

              op   <= op_write;
              bits <= 9;
              tx   <= din & '1';

            when "10" =>

              op   <= op_read;
              bits <= 9;
              tx   <= x"FF" & last;

            when others =>

              op <= op_stop;

          end case;

        end if;
      elsif timer /= QUARTER - 1 then
        timer <= timer + 1;
        if timer = 0 then -- the first clock of each quarter moves the wires

          case phase is

            when 0 =>

              sda_low <= not tx(8);
              if op = op_start then
                sda_low <= '0';
              elsif op = op_stop then
                sda_low <= '1';
              end if;

            when 1 =>

              scl_low <= '0';

            when 2 =>

              if op = op_start then
                sda_low <= '1';
              elsif op = op_stop then
                sda_low <= '0';
              end if;
              rx <= rx(7 downto 0) & sda_sync(1);

            when 3 =>

              if op /= op_stop then
                scl_low <= '1';
              end if;

          end case;

        end if;
      elsif not (phase = 1 and scl_sync(1) = '0') then
        -- Leave quarter 1 only once SCL is really high: a slow device may hold it low.
        timer <= 0;
        if phase = 3 then
          phase <= 0;
          tx    <= tx(7 downto 0) & '1';
          bits  <= bits - 1;
          if bits = 1 then
            busy <= '0';
          end if;
        else
          phase <= phase + 1;
        end if;
      end if;
    end if;

  end process;

end architecture rtl;
