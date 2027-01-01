-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- ddr_rx: one DDR data line and its clock in, aligned bytes out.
-- RFSoC University, F6 module 12. Given; bit_align inside it is your job.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity ddr_rx is
  generic (
    WINDOW_PS : natural := 0
  );
  port (
    rx_clk  : in    std_logic;
    rx_d    : in    std_logic;
    train   : in    std_logic;                    -- the far end is sending the training byte
    pair    : out   std_logic_vector(1 downto 0); -- the two bits of each clock, first one in bit 0
    valid   : out   std_logic;                    -- word is new
    word    : out   std_logic_vector(7 downto 0); -- first bit received in bit 0
    aligned : out   std_logic
  );
end entity ddr_rx;

architecture rtl of ddr_rx is

  signal pair_i    : std_logic_vector(1 downto 0);
  signal shift     : std_logic_vector(7 downto 0) := (others => '0');
  signal count     : unsigned(1 downto 0)         := "00";
  signal raw_valid : std_logic                    := '0';

begin

  pair <= pair_i;

  iddr : entity work.iddr_model
    generic map (
      WINDOW_PS => WINDOW_PS
    )
    port map (
      c  => rx_clk,
      d  => rx_d,
      q1 => pair_i(0),
      q2 => pair_i(1)
    );

  process (rx_clk)
  begin

    if rising_edge(rx_clk) then
      shift     <= pair_i & shift(7 downto 2);
      count     <= count + 1;
      raw_valid <= '0';
      if count = 3 then
        raw_valid <= '1';
      end if;
    end if;

  end process;

  align : entity work.bit_align
    port map (
      clk       => rx_clk,
      train     => train,
      in_valid  => raw_valid,
      in_word   => shift,
      out_valid => valid,
      out_word  => word,
      aligned   => aligned
    );

end architecture rtl;
