-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Capture PL SYSREF once, on the PL clock, then move it to the AXI4-Stream clock.
-- pl_clk and fab_clk must be related: fab_clk comes from an MMCM fed by pl_clk.

library ieee;
  use ieee.std_logic_1164.all;

entity sysref_capture is
  generic (
    FAB_STAGES : positive := 2 -- 2 or more
  );
  port (
    pl_clk      : in    std_logic;
    fab_clk     : in    std_logic;
    sysref_in   : in    std_logic;
    user_sysref : out   std_logic;
    sysref_rise : out   std_logic
  );
end entity sysref_capture;

architecture rtl of sysref_capture is

  signal captured : std_logic                                 := '0';
  signal pipe     : std_logic_vector(FAB_STAGES - 1 downto 0) := (others => '0');
  signal last     : std_logic                                 := '0';

  -- One flip-flop, in the input pad, so the path of the data is the same in every build.
  attribute iob : string;
  attribute iob of captured : signal is "TRUE";

begin

  -- This register decides which clock edge SYSREF belongs to. Nothing after it can change that.
  capture : process (pl_clk)
  begin

    if rising_edge(pl_clk) then
      captured <= sysref_in;
    end if;

  end process capture;

  move : process (fab_clk)
  begin

    if rising_edge(fab_clk) then
      pipe <= pipe(FAB_STAGES - 2 downto 0) & captured;
      last <= pipe(FAB_STAGES - 1);
    end if;

  end process move;

  user_sysref <= pipe(FAB_STAGES - 1);
  sysref_rise <= pipe(FAB_STAGES - 1) and not last;

end architecture rtl;
