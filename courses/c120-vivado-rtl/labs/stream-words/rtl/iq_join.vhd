-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- iq_join: the two streams of one RF-ADC become one stream of complex samples.
-- RFSoC University, 120 module 9. Complete.
--
-- A dual ADC tile sends I on one stream and Q on another, SAMPLES of each per beat, oldest
-- in the lowest bits. The output is I0 in bits 15:0, Q0 in 31:16, I1 in 47:32 and so on,
-- which is the order an RF-DAC stream expects, and the order of int16 pairs in memory.

library ieee;
  use ieee.std_logic_1164.all;

entity iq_join is
  generic (
    SAMPLES : positive := 8
  );
  port (
    i_tdata   : in    std_logic_vector(16 * SAMPLES - 1 downto 0);
    i_tvalid  : in    std_logic;
    q_tdata   : in    std_logic_vector(16 * SAMPLES - 1 downto 0);
    q_tvalid  : in    std_logic;
    iq_tdata  : out   std_logic_vector(32 * SAMPLES - 1 downto 0);
    iq_tvalid : out   std_logic
  );
end entity iq_join;

architecture rtl of iq_join is

begin

  each_sample : for k in 0 to SAMPLES - 1 generate
    iq_tdata(32 * k + 15 downto 32 * k)      <= i_tdata(16 * k + 15 downto 16 * k);
    iq_tdata(32 * k + 31 downto 32 * k + 16) <= q_tdata(16 * k + 15 downto 16 * k);
  end generate each_sample;

  iq_tvalid <= i_tvalid and q_tvalid;

end architecture rtl;
