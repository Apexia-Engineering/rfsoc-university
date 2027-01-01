-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- axis_capture: cut one packet of a known length out of a stream that cannot wait.
-- RFSoC University, 120 module 11 (your turn).
--
--   arm        one clock high: take the next capture. Ignored while busy or if beats is 0
--   trig_en    0: start with the next valid beat.  1: start with the first valid beat with trig high
--   beats      length of the packet, 1 to 2^24 - 1. Read at arm
--   overflow   a beat could not be handed over and was lost. Holds until the next arm
--   gap        a clock inside the capture carried no beat. Holds until the next arm
--
-- The RF-ADC ignores TREADY, so this is the one place where "the far side is not
-- ready" turns into a lost sample. It is therefore the one place that has to say so.
-- The packet always ends after `beats` beats, lost ones not counted, so the DMA
-- finishes and software can read the flag.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity axis_capture is
  generic (
    WIDTH : positive := 32
  );
  port (
    aclk          : in    std_logic;
    aresetn       : in    std_logic;
    arm           : in    std_logic;
    trig_en       : in    std_logic;
    trig          : in    std_logic;
    beats         : in    std_logic_vector(23 downto 0);
    busy          : out   std_logic;
    done          : out   std_logic;
    overflow      : out   std_logic;
    gap           : out   std_logic;
    s_axis_tdata  : in    std_logic_vector(WIDTH - 1 downto 0);
    s_axis_tvalid : in    std_logic;
    s_axis_tready : out   std_logic;
    m_axis_tdata  : out   std_logic_vector(WIDTH - 1 downto 0);
    m_axis_tvalid : out   std_logic;
    m_axis_tlast  : out   std_logic;
    m_axis_tready : in    std_logic
  );
end entity axis_capture;

architecture rtl of axis_capture is

  type state_t is (idle, armed, run, drain);

  signal state     : state_t;
  signal wait_trig : std_logic;
  signal left      : unsigned(23 downto 0); -- beats still to load, less one
  signal valid     : std_logic;
  signal first     : std_logic;
  signal wanted    : std_logic;
  signal can_load  : std_logic;
  signal load      : std_logic;

begin

  first    <= '1' when state = armed and s_axis_tvalid = '1' and (trig = '1' or wait_trig = '0') else
              '0';
  wanted   <= '1' when first = '1' or (state = run and s_axis_tvalid = '1') else
              '0';
  can_load <= '1'; -- TODO 1: true when the output register is empty or is being emptied now
  load     <= wanted and can_load;

  s_axis_tready <= '1';
  m_axis_tvalid <= valid;
  busy          <= '0' when state = idle else
                   '1';

  process (aclk)
  begin

    if rising_edge(aclk) then
      -- The output register. Once TVALID is high, nothing changes until TREADY.
      if can_load = '1' then
        valid <= load;
      end if;
      if load = '1' then
        m_axis_tdata <= s_axis_tdata;
        m_axis_tlast <= '0';                         -- TODO 2: high on the last beat only. `left` counts down
        left         <= left - 1;
      end if;

      -- TODO 3: set overflow when a beat is wanted and the output register cannot take it.
      -- TODO 4: set gap when a clock in run brings no beat.

      case state is

        when idle =>

          if arm = '1' and unsigned(beats) /= 0 then
            state     <= armed;
            wait_trig <= trig_en;
            left      <= unsigned(beats) - 1;
            done      <= '0';
            overflow  <= '0';
            gap       <= '0';
          end if;

        when armed =>

          if load = '1' and left = 0 then
            state <= drain;
          elsif first = '1' then
            state <= run;
          end if;

        when run =>

          if load = '1' and left = 0 then
            state <= drain;
          end if;

        when drain =>                                -- the last beat waits in the register

          if can_load = '1' then
            state <= idle;
            done  <= '1';
          end if;

      end case;

      if aresetn = '0' then
        state    <= idle;
        valid    <= '0';
        done     <= '0';
        overflow <= '0';
        gap      <= '0';
      end if;
    end if;

  end process;

end architecture rtl;
