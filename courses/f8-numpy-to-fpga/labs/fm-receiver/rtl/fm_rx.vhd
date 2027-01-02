-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fm_rx: the FM broadcast receiver. 1.92 MSPS I/Q in, 48 kSPS audio out.
-- The clock must run at least 16 times faster than the input samples arrive.
-- RFSoC University, F8 module 9. Given complete: it only connects the blocks.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity fm_rx is
  generic (
    SINE_FILE  : string := "tables/sine.hex";
    CHAN_FILE  : string := "tables/chan.hex";
    AUDIO_FILE : string := "tables/audio.hex"
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    s_valid : in    std_logic;
    s_i     : in    signed(15 downto 0);
    s_q     : in    signed(15 downto 0);
    m_valid : out   std_logic;
    m_audio : out   signed(15 downto 0);
    overrun : out   std_logic -- sticky: the clock is too slow for the sample rate
  );
end entity fm_rx;

architecture rtl of fm_rx is

  signal mix_v  : std_logic;
  signal mix_i  : signed(15 downto 0);
  signal mix_q  : signed(15 downto 0);
  signal chan_v : std_logic;
  signal chan_i : signed(15 downto 0);
  signal chan_q : signed(15 downto 0);
  signal disc_v : std_logic;
  signal disc   : signed(15 downto 0);
  signal wide_v : std_logic;
  signal wide   : signed(15 downto 0);
  signal over_i : std_logic;
  signal over_q : std_logic;
  signal over_a : std_logic;

begin

  mixer : entity work.fm_mixer
    generic map (
      SINE_FILE => SINE_FILE
    )
    port map (
      clk     => clk,
      rst     => rst,
      s_valid => s_valid,
      s_i     => s_i,
      s_q     => s_q,
      m_valid => mix_v,
      m_i     => mix_i,
      m_q     => mix_q
    );

  chan_filter_i : entity work.fir_decim
    generic map (
      N         => 128,
      R         => 8,
      SHIFT     => 18,
      TAPS_FILE => CHAN_FILE
    )
    port map (
      clk     => clk,
      rst     => rst,
      s_valid => mix_v,
      s_data  => mix_i,
      m_valid => chan_v,
      m_data  => chan_i,
      overrun => over_i
    );

  -- The Q filter runs in step with the I filter, so one of the two valids is enough.
  chan_filter_q : entity work.fir_decim
    generic map (
      N         => 128,
      R         => 8,
      SHIFT     => 18,
      TAPS_FILE => CHAN_FILE
    )
    port map (
      clk     => clk,
      rst     => rst,
      s_valid => mix_v,
      s_data  => mix_q,
      m_valid => open,
      m_data  => chan_q,
      overrun => over_q
    );

  discriminator : entity work.fm_discriminator
    port map (
      clk     => clk,
      rst     => rst,
      s_valid => chan_v,
      s_i     => chan_i,
      s_q     => chan_q,
      m_valid => disc_v,
      m_data  => disc
    );

  audio_filter : entity work.fir_decim
    generic map (
      N         => 256,
      R         => 5,
      SHIFT     => 17,
      TAPS_FILE => AUDIO_FILE
    )
    port map (
      clk     => clk,
      rst     => rst,
      s_valid => disc_v,
      s_data  => disc,
      m_valid => wide_v,
      m_data  => wide,
      overrun => over_a
    );

  deemph : entity work.deemphasis
    port map (
      clk     => clk,
      rst     => rst,
      s_valid => wide_v,
      s_data  => wide,
      m_valid => m_valid,
      m_data  => m_audio
    );

  overrun <= over_i or over_q or over_a;

end architecture rtl;
