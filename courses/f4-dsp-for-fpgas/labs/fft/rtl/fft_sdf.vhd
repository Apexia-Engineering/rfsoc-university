-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fft_sdf: a streaming FFT of N = 2**N_LOG2 points. One complex sample goes in and
-- one bin comes out on every clock, with no gaps between frames. It computes X[k] / N
-- and sends the bins in bit-reversed order. RFSoC University, F4 module 6.
-- Latency: N - 1 clocks of delay lines plus 3 per stage.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity fft_sdf is
  generic (
    N_LOG2 : positive range 3 to 6 := 4
  );
  port (
    clk     : in    std_logic;
    start_i : in    std_logic; -- high with sample 0 of a frame
    re_i    : in    signed(15 downto 0);
    im_i    : in    signed(15 downto 0);
    start_o : out   std_logic; -- high with the first output of a frame
    re_o    : out   signed(15 downto 0);
    im_o    : out   signed(15 downto 0)
  );
end entity fft_sdf;

architecture rtl of fft_sdf is

  type sample_array is array(natural range <>) of signed(15 downto 0);

  signal start  : std_logic_vector(0 to N_LOG2);
  signal re, im : sample_array(0 to N_LOG2);

begin

  start(0) <= start_i;
  re(0)    <= re_i;
  im(0)    <= im_i;

  stages : for s in 0 to N_LOG2 - 1 generate

    -- The delay halves from stage to stage: N/2, N/4 ... 1.
    stage : entity work.sdf_stage
      generic map (
        D_LOG2 => N_LOG2 - 1 - s
      )
      port map (
        clk     => clk,
        start_i => start(s),
        re_i    => re(s),
        im_i    => im(s),
        start_o => start(s + 1),
        re_o    => re(s + 1),
        im_o    => im(s + 1)
      );

  end generate stages;

  start_o <= start(N_LOG2);
  re_o    <= re(N_LOG2);
  im_o    <= im(N_LOG2);

end architecture rtl;
