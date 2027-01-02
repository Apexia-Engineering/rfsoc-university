-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- word_cross: move any word across clocks with a request and an acknowledge.
-- RFSoC University, F6 module 9. Given.
--
-- The data never passes through a synchronizer. It sits still in held while
-- one bit, req, crosses; dst_data is loaded only when req has arrived, and held
-- may not change until ack has come back. Two-phase: each flip of req is one
-- word, each flip of ack answers it.

library ieee;
use ieee.std_logic_1164.all;

entity word_cross is
  generic (
    WIDTH     : positive := 16;
    WINDOW_PS : natural  := 0
  );
  port (
    src_clk   : in    std_logic;
    src_valid : in    std_logic;
    src_ready : out   std_logic;
    src_data  : in    std_logic_vector(WIDTH - 1 downto 0);
    dst_clk   : in    std_logic;
    dst_valid : out   std_logic; -- high for one dst_clk per word
    dst_data  : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity word_cross;

architecture rtl of word_cross is

  signal valid_r : std_logic                            := '0';
  signal data_r  : std_logic_vector(WIDTH - 1 downto 0) := (others => '0');
  signal held    : std_logic_vector(WIDTH - 1 downto 0) := (others => '0');
  signal req     : std_logic_vector(0 downto 0)         := "0";
  signal ack     : std_logic_vector(0 downto 0)         := "0";
  signal req_dst : std_logic_vector(0 downto 0);
  signal ack_src : std_logic_vector(0 downto 0);

begin

  src_ready <= '1' when req = ack_src else
               '0';
  dst_valid <= valid_r;
  dst_data  <= data_r;

  process (src_clk)
  begin

    if rising_edge(src_clk) then
      if src_valid = '1' and req = ack_src then
        held <= src_data;
        req  <= not req;
      end if;
    end if;

  end process;

  sync_req : entity work.sync_bits
    generic map (
      WINDOW_PS => WINDOW_PS,
      SEED      => 3
    )
    port map (
      clk => dst_clk,
      d   => req,
      q   => req_dst
    );

  sync_ack : entity work.sync_bits
    generic map (
      WINDOW_PS => WINDOW_PS,
      SEED      => 5
    )
    port map (
      clk => src_clk,
      d   => ack,
      q   => ack_src
    );

  process (dst_clk)
  begin

    if rising_edge(dst_clk) then
      valid_r <= '0';
      if req_dst /= ack then
        valid_r <= '1';
        data_r  <= held;
        ack     <= req_dst;
      end if;
    end if;

  end process;

end architecture rtl;
