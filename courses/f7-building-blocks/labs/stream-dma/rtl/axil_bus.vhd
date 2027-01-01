-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The AXI4-Lite side of a register block, turned into a simple bus.
-- wr_en is high for one clock per write, rd_en for one clock per read. The
-- registers answer in that same clock: rd_data, and wr_err or rd_err for an
-- address they do not have. Byte strobes are passed on as wr_strb.

library ieee;
use ieee.std_logic_1164.all;

entity axil_bus is
  generic (
    ADDR_W : positive := 8
  );
  port (
    aclk           : in    std_logic;
    aresetn        : in    std_logic;
    s_axil_awaddr  : in    std_logic_vector(ADDR_W - 1 downto 0);
    s_axil_awvalid : in    std_logic;
    s_axil_awready : out   std_logic;
    s_axil_wdata   : in    std_logic_vector(31 downto 0);
    s_axil_wstrb   : in    std_logic_vector(3 downto 0);
    s_axil_wvalid  : in    std_logic;
    s_axil_wready  : out   std_logic;
    s_axil_bresp   : out   std_logic_vector(1 downto 0);
    s_axil_bvalid  : out   std_logic;
    s_axil_bready  : in    std_logic;
    s_axil_araddr  : in    std_logic_vector(ADDR_W - 1 downto 0);
    s_axil_arvalid : in    std_logic;
    s_axil_arready : out   std_logic;
    s_axil_rdata   : out   std_logic_vector(31 downto 0);
    s_axil_rresp   : out   std_logic_vector(1 downto 0);
    s_axil_rvalid  : out   std_logic;
    s_axil_rready  : in    std_logic;
    wr_en          : out   std_logic;
    wr_addr        : out   std_logic_vector(ADDR_W - 1 downto 0);
    wr_data        : out   std_logic_vector(31 downto 0);
    wr_strb        : out   std_logic_vector(3 downto 0);
    wr_err         : in    std_logic;
    rd_en          : out   std_logic;
    rd_addr        : out   std_logic_vector(ADDR_W - 1 downto 0);
    rd_data        : in    std_logic_vector(31 downto 0);
    rd_err         : in    std_logic
  );
end entity axil_bus;

architecture rtl of axil_bus is

  constant OKAY   : std_logic_vector(1 downto 0) := "00";
  constant SLVERR : std_logic_vector(1 downto 0) := "10";

  signal live    : std_logic;
  signal aw_full : std_logic;
  signal w_full  : std_logic;

begin

  s_axil_awready <= live and not aw_full;
  s_axil_wready  <= live and not w_full;
  wr_en          <= aw_full and w_full and (not s_axil_bvalid or s_axil_bready);
  s_axil_arready <= live and (not s_axil_rvalid or s_axil_rready);
  rd_en          <= s_axil_arvalid and s_axil_arready;
  rd_addr        <= s_axil_araddr;

  channels : process (aclk)
  begin

    if rising_edge(aclk) then
      live <= aresetn;
      if aresetn = '0' then
        aw_full       <= '0';
        w_full        <= '0';
        s_axil_bvalid <= '0';
        s_axil_rvalid <= '0';
      else
        if s_axil_awvalid = '1' and s_axil_awready = '1' then
          aw_full <= '1';
          wr_addr <= s_axil_awaddr;
        end if;
        if s_axil_wvalid = '1' and s_axil_wready = '1' then
          w_full  <= '1';
          wr_data <= s_axil_wdata;
          wr_strb <= s_axil_wstrb;
        end if;
        if s_axil_bready = '1' then
          s_axil_bvalid <= '0';
        end if;
        if wr_en = '1' then
          aw_full       <= '0';
          w_full        <= '0';
          s_axil_bvalid <= '1';
          s_axil_bresp  <= SLVERR when wr_err = '1' else OKAY;
        end if;
        if s_axil_arready = '1' then
          s_axil_rvalid <= s_axil_arvalid;
        end if;
        if rd_en = '1' then
          s_axil_rdata <= rd_data;
          s_axil_rresp <= SLVERR when rd_err = '1' else OKAY;
        end if;
      end if;
    end if;

  end process channels;

end architecture rtl;
