-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Four LEDs that software controls through one 32-bit register, and a second register that
-- software can read. An AXI GPIO block holds both.
--
--   ctrl   bits 3 to 0     which LEDs are on
--          bits 15 to 8    brightness: 0 is off, 255 is fully on
--          bit 16          led(0) beats once a second instead of showing bit 0
--   status bits 3 to 0     the slide switches
--          bits 7 to 4     the push buttons
--          bits 31 to 8    milliseconds since reset, counted with this clock

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity led_ctrl is
  generic (
    CLK_HZ  : positive := 100_000_000;
    PWM_DIV : positive := 256 -- clocks per brightness step
  );
  port (
    clk    : in    std_logic;
    resetn : in    std_logic; -- low means reset
    ctrl   : in    std_logic_vector(31 downto 0);
    status : out   std_logic_vector(31 downto 0);
    sw     : in    std_logic_vector(3 downto 0);
    pb     : in    std_logic_vector(3 downto 0);
    led    : out   std_logic_vector(3 downto 0)
  );
end entity led_ctrl;

architecture rtl of led_ctrl is

  constant MS_CLOCKS : positive := CLK_HZ / 1000;

  signal ms_div   : natural range 0 to MS_CLOCKS - 1 := 0;
  signal ms_count : unsigned(23 downto 0)            := (others => '0');
  signal beat_div : natural range 0 to 499           := 0;
  signal beat     : std_logic                        := '0';

  signal prescale : natural range 0 to PWM_DIV - 1 := 0;
  signal step     : natural range 0 to 254         := 0;
  -- Switches and buttons have no clock of their own, so they pass through two flip-flops first.
  signal inputs_meta : std_logic_vector(7 downto 0) := (others => '0');
  signal inputs      : std_logic_vector(7 downto 0) := (others => '0');

  attribute async_reg                : string;
  attribute async_reg of inputs_meta : signal is "TRUE";
  attribute async_reg of inputs      : signal is "TRUE";

begin

  sync : process (clk)
  begin

    if rising_edge(clk) then
      inputs_meta <= pb & sw;
      inputs      <= inputs_meta;
    end if;

  end process sync;

  -- One tick per millisecond, and everything slow is counted in ticks.
  timebase : process (clk)
  begin

    if rising_edge(clk) then
      if resetn = '0' then
        ms_div   <= 0;
        ms_count <= (others => '0');
        beat_div <= 0;
        beat     <= '0';
      elsif ms_div = MS_CLOCKS - 1 then
        ms_div   <= 0;
        ms_count <= ms_count + 1;
        if beat_div = 499 then
          beat_div <= 0;
          beat     <= not beat;
        else
          beat_div <= beat_div + 1;
        end if;
      else
        ms_div <= ms_div + 1;
      end if;
    end if;

  end process timebase;

  -- 255 steps, not 256. Then brightness 0 is never on and brightness 255 is never off.
  pwm : process (clk)
  begin

    if rising_edge(clk) then
      if resetn = '0' then
        prescale <= 0;
        step     <= 0;
      elsif prescale = PWM_DIV - 1 then
        prescale <= 0;
        step     <= 0 when step = 254 else step + 1;
      else
        prescale <= prescale + 1;
      end if;
    end if;

  end process pwm;

  outputs : process (clk)
  begin

    if rising_edge(clk) then
      if resetn = '0' then
        led <= (others => '0');
      else
        led <= ctrl(3 downto 0);
        if ctrl(16) = '1' then
          led(0) <= beat;
        end if;
        if step >= unsigned(ctrl(15 downto 8)) then
          led <= (others => '0');
        end if;
      end if;
    end if;

  end process outputs;

  status <= std_logic_vector(ms_count) & inputs;

end architecture rtl;
