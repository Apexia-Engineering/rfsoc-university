-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Measure and correct TILES streams against one PL SYSREF. Software reads count and lane,
-- works out the delays and writes them to amount: the same split as the real thing.

library ieee;
  use ieee.std_logic_1164.all;

entity tile_align is
  generic (
    TILES  : positive := 4;
    LANES  : positive := 8;
    SAMP_W : positive := 16
  );
  port (
    clk         : in    std_logic;
    rst         : in    std_logic;
    sysref_rise : in    std_logic;
    din         : in    std_logic_vector(TILES * LANES * SAMP_W - 1 downto 0);
    marker      : in    std_logic_vector(TILES * LANES - 1 downto 0);
    amount      : in    std_logic_vector(TILES * 5 - 1 downto 0);
    count       : out   std_logic_vector(TILES * 8 - 1 downto 0);
    lane        : out   std_logic_vector(TILES * 4 - 1 downto 0);
    done        : out   std_logic_vector(TILES - 1 downto 0);
    dout        : out   std_logic_vector(TILES * LANES * SAMP_W - 1 downto 0)
  );
end entity tile_align;

architecture rtl of tile_align is

  constant WORD_W : positive := LANES * SAMP_W;

begin

  tile : for t in 0 to TILES - 1 generate

    meter : entity work.marker_meter
      generic map (
        LANES => LANES
      )
      port map (
        clk         => clk,
        rst         => rst,
        sysref_rise => sysref_rise,
        marker      => marker((t + 1) * LANES - 1 downto t * LANES),
        count       => count((t + 1) * 8 - 1 downto t * 8),
        lane        => lane((t + 1) * 4 - 1 downto t * 4),
        done        => done(t)
      );

    delay : entity work.sample_delay
      generic map (
        LANES  => LANES,
        SAMP_W => SAMP_W
      )
      port map (
        clk    => clk,
        amount => amount((t + 1) * 5 - 1 downto t * 5),
        din    => din((t + 1) * WORD_W - 1 downto t * WORD_W),
        dout   => dout((t + 1) * WORD_W - 1 downto t * WORD_W)
      );

  end generate tile;

end architecture rtl;
