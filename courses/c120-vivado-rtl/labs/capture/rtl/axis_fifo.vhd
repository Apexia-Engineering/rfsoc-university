-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- axis_fifo: an AXI4-Stream FIFO between two unrelated clocks, 2^ADDR_WIDTH beats deep.
-- RFSoC University, 120 module 11. Given: it stands in for AMD's AXI4-Stream Data FIFO
-- so that the whole path simulates in open tools. In Vivado use AMD's: it carries its own
-- timing constraints, and this one has none.
--
-- The pointers cross in Gray code, one changing bit per step, so the worst a
-- synchronizer can see is a pointer that is one step old.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity axis_fifo is
  generic (
    WIDTH      : positive := 32;
    ADDR_WIDTH : positive := 5
  );
  port (
    s_aclk        : in    std_logic;
    s_axis_tdata  : in    std_logic_vector(WIDTH - 1 downto 0);
    s_axis_tlast  : in    std_logic;
    s_axis_tvalid : in    std_logic;
    s_axis_tready : out   std_logic;
    m_aclk        : in    std_logic;
    m_axis_tdata  : out   std_logic_vector(WIDTH - 1 downto 0);
    m_axis_tlast  : out   std_logic;
    m_axis_tvalid : out   std_logic;
    m_axis_tready : in    std_logic
  );
end entity axis_fifo;

architecture rtl of axis_fifo is

  subtype ptr_t is unsigned(ADDR_WIDTH downto 0);

  type mem_t is array(0 to 2 ** ADDR_WIDTH - 1) of std_logic_vector(WIDTH downto 0);

  function to_gray (
    b : ptr_t
  ) return ptr_t is
  begin

    return b xor shift_right(b, 1);

  end function to_gray;

  signal mem : mem_t;

  signal wbin      : ptr_t := (others => '0');
  signal wgray     : ptr_t := (others => '0');
  signal rbin      : ptr_t := (others => '0');
  signal rgray     : ptr_t := (others => '0');
  signal rgray_s1  : ptr_t := (others => '0');
  signal rgray_s2  : ptr_t := (others => '0');
  signal wgray_m1  : ptr_t := (others => '0');
  signal wgray_m2  : ptr_t := (others => '0');
  signal rgray_lap : ptr_t;
  signal word      : std_logic_vector(WIDTH downto 0);
  signal ready     : std_logic;
  signal valid     : std_logic;

  attribute async_reg : string;
  attribute async_reg of rgray_s1 : signal is "true";
  attribute async_reg of rgray_s2 : signal is "true";
  attribute async_reg of wgray_m1 : signal is "true";
  attribute async_reg of wgray_m2 : signal is "true";

begin

  -- Full when the write pointer is one whole lap ahead: in Gray code, the top two bits differ.
  rgray_lap <= not rgray_s2(ADDR_WIDTH downto ADDR_WIDTH - 1) & rgray_s2(ADDR_WIDTH - 2 downto 0);
  ready     <= '0' when wgray = rgray_lap else
               '1';
  valid     <= '0' when rgray = wgray_m2 else
               '1';

  s_axis_tready <= ready;
  m_axis_tvalid <= valid;
  word          <= mem(to_integer(rbin(ADDR_WIDTH - 1 downto 0)));
  m_axis_tdata  <= word(WIDTH - 1 downto 0);
  m_axis_tlast  <= word(WIDTH);

  write_side : process (s_aclk)

    variable nxt : ptr_t;

  begin

    if rising_edge(s_aclk) then
      nxt := wbin;
      if s_axis_tvalid = '1' and ready = '1' then
        mem(to_integer(wbin(ADDR_WIDTH - 1 downto 0))) <= s_axis_tlast & s_axis_tdata;
        nxt                                            := wbin + 1;
      end if;
      wbin     <= nxt;
      wgray    <= to_gray(nxt);
      rgray_s1 <= rgray;
      rgray_s2 <= rgray_s1;
    end if;

  end process write_side;

  read_side : process (m_aclk)

    variable nxt : ptr_t;

  begin

    if rising_edge(m_aclk) then
      nxt := rbin;
      if valid = '1' and m_axis_tready = '1' then
        nxt := rbin + 1;
      end if;
      rbin     <= nxt;
      rgray    <= to_gray(nxt);
      wgray_m1 <= wgray;
      wgray_m2 <= wgray_m1;
    end if;

  end process read_side;

end architecture rtl;
