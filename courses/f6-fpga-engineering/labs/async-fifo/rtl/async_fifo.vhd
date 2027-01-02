-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- async_fifo: words in on wclk, the same words out on rclk, in order.
-- RFSoC University, F6 module 9. Your job.
--
-- This starter passes an ordinary simulation. It sends binary pointers across, so
-- it fails as soon as capture is random. Change what is marked 1 and 2.
--
-- rdata shows the oldest word whenever rempty is low; ren takes it. Writes while
-- wfull and reads while rempty are ignored. Each side resets on its own clock;
-- hold both resets together for a few cycles of the slower clock.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity async_fifo is
  generic (
    WIDTH     : positive := 16;
    ADDR_BITS : positive := 4; -- depth is 2 to this power
    STAGES    : positive := 2;
    WINDOW_PS : natural  := 0; -- simulation only: see meta_ff in cdc-inject
    SKEW_PS   : natural  := 0  -- simulation only: see skewed_bus in cdc-inject
  );
  port (
    wclk   : in    std_logic;
    wrst   : in    std_logic;
    wen    : in    std_logic;
    wdata  : in    std_logic_vector(WIDTH - 1 downto 0);
    wfull  : out   std_logic;
    rclk   : in    std_logic;
    rrst   : in    std_logic;
    ren    : in    std_logic;
    rdata  : out   std_logic_vector(WIDTH - 1 downto 0);
    rempty : out   std_logic
  );
end entity async_fifo;

architecture rtl of async_fifo is

  subtype ptr_t is unsigned(ADDR_BITS downto 0); -- one bit more than the address, to tell full from empty

  type mem_t is array(0 to 2 ** ADDR_BITS - 1) of std_logic_vector(WIDTH - 1 downto 0);

  function to_gray (
    b : ptr_t
  ) return ptr_t is
  begin

    return b; -- 1. Gray-code it

  end function to_gray;

  signal mem        : mem_t;
  signal wbin       : ptr_t     := (others => '0');
  signal wbin_next  : ptr_t;
  signal wgray      : ptr_t     := (others => '0');
  signal wgray_wire : std_logic_vector(ADDR_BITS downto 0); -- after the routing between the clocks
  signal wgray_rclk : std_logic_vector(ADDR_BITS downto 0);
  signal full       : std_logic := '0';
  signal rbin       : ptr_t     := (others => '0');
  signal rbin_next  : ptr_t;
  signal rgray      : ptr_t     := (others => '0');
  signal rgray_wire : std_logic_vector(ADDR_BITS downto 0);
  signal rgray_wclk : std_logic_vector(ADDR_BITS downto 0);
  signal empty      : std_logic := '1';

begin

  -- ---------------------------------------------------------------- write side
  wfull     <= full;
  wbin_next <= wbin + 1 when wen = '1' and full = '0' else
               wbin;

  process (wclk)

    variable top : ptr_t;

  begin

    if rising_edge(wclk) then
      if wen = '1' and full = '0' then
        mem(to_integer(wbin(ADDR_BITS - 1 downto 0))) <= wdata;
      end if;
      if wrst = '1' then
        wbin  <= (others => '0');
        wgray <= (others => '0');
        full  <= '0';
      else
        wbin  <= wbin_next;
        wgray <= to_gray(wbin_next);
        full  <= '0';
        -- Full: the write pointer is a whole memory ahead. In binary that is the
        -- read pointer with its top bit inverted. 2. What is it in Gray code?
        top            := unsigned(rgray_wclk);
        top(ADDR_BITS) := not top(ADDR_BITS);
        if to_gray(wbin_next) = top then
          full <= '1';
        end if;
      end if;
    end if;

  end process;

  -- ----------------------------------------------------------------- read side
  rempty    <= empty;
  rbin_next <= rbin + 1 when ren = '1' and empty = '0' else
               rbin;
  rdata     <= mem(to_integer(rbin(ADDR_BITS - 1 downto 0)));

  process (rclk)
  begin

    if rising_edge(rclk) then
      if rrst = '1' then
        rbin  <= (others => '0');
        rgray <= (others => '0');
        empty <= '1';
      else
        rbin  <= rbin_next;
        rgray <= to_gray(rbin_next);
        empty <= '0';
        if to_gray(rbin_next) = unsigned(wgray_rclk) then
          empty <= '1';
        end if;
      end if;
    end if;

  end process;

  -- ------------------------------------------------- the only crossings: two pointers
  wires_w2r : entity work.skewed_bus
    generic map (
      WIDTH   => ADDR_BITS + 1,
      SKEW_PS => SKEW_PS
    )
    port map (
      d => std_logic_vector(wgray),
      q => wgray_wire
    );

  wires_r2w : entity work.skewed_bus
    generic map (
      WIDTH   => ADDR_BITS + 1,
      SKEW_PS => SKEW_PS
    )
    port map (
      d => std_logic_vector(rgray),
      q => rgray_wire
    );

  sync_w2r : entity work.sync_bits
    generic map (
      WIDTH     => ADDR_BITS + 1,
      STAGES    => STAGES,
      WINDOW_PS => WINDOW_PS,
      SEED      => 11
    )
    port map (
      clk => rclk,
      d   => wgray_wire,
      q   => wgray_rclk
    );

  sync_r2w : entity work.sync_bits
    generic map (
      WIDTH     => ADDR_BITS + 1,
      STAGES    => STAGES,
      WINDOW_PS => WINDOW_PS,
      SEED      => 13
    )
    port map (
      clk => wclk,
      d   => rgray_wire,
      q   => rgray_wclk
    );

end architecture rtl;
