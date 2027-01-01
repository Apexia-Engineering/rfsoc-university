-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Collects four events into one interrupt line for the processor.
--   0x00 PENDING  one bit per event, set on its rising edge; write 1 to clear
--   0x04 ENABLE   which pending bits drive irq
-- irq must be a level that stays high for as long as an enabled bit is pending.
-- In this version it is a pulse of one clock, and nothing remembers the event.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity irq_ctrl is
  port (
    aclk           : in    std_logic;
    aresetn        : in    std_logic;
    s_axil_awaddr  : in    std_logic_vector(7 downto 0);
    s_axil_awvalid : in    std_logic;
    s_axil_awready : out   std_logic;
    s_axil_wdata   : in    std_logic_vector(31 downto 0);
    s_axil_wstrb   : in    std_logic_vector(3 downto 0);
    s_axil_wvalid  : in    std_logic;
    s_axil_wready  : out   std_logic;
    s_axil_bresp   : out   std_logic_vector(1 downto 0);
    s_axil_bvalid  : out   std_logic;
    s_axil_bready  : in    std_logic;
    s_axil_araddr  : in    std_logic_vector(7 downto 0);
    s_axil_arvalid : in    std_logic;
    s_axil_arready : out   std_logic;
    s_axil_rdata   : out   std_logic_vector(31 downto 0);
    s_axil_rresp   : out   std_logic_vector(1 downto 0);
    s_axil_rvalid  : out   std_logic;
    s_axil_rready  : in    std_logic;
    event_in       : in    std_logic_vector(3 downto 0);  -- in the aclk domain; one clock is enough
    irq            : out   std_logic
  );
end entity irq_ctrl;

architecture rtl of irq_ctrl is

  signal wr_en   : std_logic;
  signal wr_addr : std_logic_vector(7 downto 0);
  signal wr_data : std_logic_vector(31 downto 0);
  signal wr_err  : std_logic;
  signal rd_addr : std_logic_vector(7 downto 0);
  signal rd_data : std_logic_vector(31 downto 0);
  signal rd_err  : std_logic;
  signal pending : std_logic_vector(3 downto 0);
  signal enable  : std_logic_vector(3 downto 0);
  signal event_q : std_logic_vector(3 downto 0);
  signal rise    : std_logic_vector(3 downto 0);
  signal clear   : std_logic_vector(3 downto 0);

begin

  bus_side : entity work.axil_bus
    generic map (
      ADDR_W => 8
    )
    port map (
      aclk           => aclk,
      aresetn        => aresetn,
      s_axil_awaddr  => s_axil_awaddr,
      s_axil_awvalid => s_axil_awvalid,
      s_axil_awready => s_axil_awready,
      s_axil_wdata   => s_axil_wdata,
      s_axil_wstrb   => s_axil_wstrb,
      s_axil_wvalid  => s_axil_wvalid,
      s_axil_wready  => s_axil_wready,
      s_axil_bresp   => s_axil_bresp,
      s_axil_bvalid  => s_axil_bvalid,
      s_axil_bready  => s_axil_bready,
      s_axil_araddr  => s_axil_araddr,
      s_axil_arvalid => s_axil_arvalid,
      s_axil_arready => s_axil_arready,
      s_axil_rdata   => s_axil_rdata,
      s_axil_rresp   => s_axil_rresp,
      s_axil_rvalid  => s_axil_rvalid,
      s_axil_rready  => s_axil_rready,
      wr_en          => wr_en,
      wr_addr        => wr_addr,
      wr_data        => wr_data,
      wr_strb        => open,
      wr_err         => wr_err,
      rd_en          => open,
      rd_addr        => rd_addr,
      rd_data        => rd_data,
      rd_err         => rd_err
    );

  wr_err  <= or wr_addr(7 downto 3); -- only 0x00 and 0x04 exist
  rd_err  <= or rd_addr(7 downto 3);
  rd_data <= (31 downto 4 => '0') & enable when rd_addr(2) = '1' else
             (31 downto 4 => '0') & pending;
  rise    <= event_in and not event_q;
  clear   <= wr_data(3 downto 0) when wr_en = '1' and wr_addr = x"00" else
             "0000";

  events : process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        event_q <= "0000";
        pending <= "0000";
        enable  <= "0000";
        irq     <= '0';
      else
        event_q <= event_in;
        -- Your code:
        --   pending: set a bit when its event rises, clear it when software writes 1 to it.
        --            If both happen in the same clock, the event must win.
        --   enable:  takes wr_data(3 downto 0) on a write to 0x04.
        --   irq:     high while any enabled bit is pending, not only when it arrives.
        irq <= '1' when rise /= "0000" else '0';
      end if;
    end if;

  end process events;

end architecture rtl;
