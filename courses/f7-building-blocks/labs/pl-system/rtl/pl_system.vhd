-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A complete capture system out of the blocks of this course.
--
--   sample_gen -> axis_fifo -> TLAST counter -> axis_skid -> s2mm_dma -> axi_mem
--
-- The processor reaches it through one AXI4-Lite port:
--   0x0000  axil_regs   CTRL bit 0 runs the source, bits 15:8 are its gap
--                       LEN is the number of beats in a packet, 0 for no TLAST at all
--                       STATUS bit 0 is set when a beat of the packet was dropped
--                       COUNT is the number of beats dropped that way
--   0x1000  s2mm_dma    the registers of PG021's S2MM channel
-- and reads the captured samples from the memory through an AXI4 read port.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity pl_system is
  generic (
    FIFO_LOG2 : positive := 6
  );
  port (
    aclk           : in    std_logic;
    aresetn        : in    std_logic;
    s_axil_awaddr  : in    std_logic_vector(15 downto 0);
    s_axil_awvalid : in    std_logic;
    s_axil_awready : out   std_logic;
    s_axil_wdata   : in    std_logic_vector(31 downto 0);
    s_axil_wstrb   : in    std_logic_vector(3 downto 0);
    s_axil_wvalid  : in    std_logic;
    s_axil_wready  : out   std_logic;
    s_axil_bresp   : out   std_logic_vector(1 downto 0);
    s_axil_bvalid  : out   std_logic;
    s_axil_bready  : in    std_logic;
    s_axil_araddr  : in    std_logic_vector(15 downto 0);
    s_axil_arvalid : in    std_logic;
    s_axil_arready : out   std_logic;
    s_axil_rdata   : out   std_logic_vector(31 downto 0);
    s_axil_rresp   : out   std_logic_vector(1 downto 0);
    s_axil_rvalid  : out   std_logic;
    s_axil_rready  : in    std_logic;
    s_axi_araddr   : in    std_logic_vector(31 downto 0);
    s_axi_arlen    : in    std_logic_vector(7 downto 0);
    s_axi_arvalid  : in    std_logic;
    s_axi_arready  : out   std_logic;
    s_axi_rdata    : out   std_logic_vector(63 downto 0);
    s_axi_rresp    : out   std_logic_vector(1 downto 0);
    s_axi_rlast    : out   std_logic;
    s_axi_rvalid   : out   std_logic;
    s_axi_rready   : in    std_logic;
    mem_busy       : in    std_logic;  -- stands for other users of the memory
    irq            : out   std_logic
  );
end entity pl_system;

architecture rtl of pl_system is

  ---------------------------------------------------------------- control
  signal m_awaddr  : std_logic_vector(15 downto 0);
  signal m_awvalid : std_logic_vector(1 downto 0);
  signal m_awready : std_logic_vector(1 downto 0);
  signal m_wdata   : std_logic_vector(31 downto 0);
  signal m_wstrb   : std_logic_vector(3 downto 0);
  signal m_wvalid  : std_logic_vector(1 downto 0);
  signal m_wready  : std_logic_vector(1 downto 0);
  signal m_bresp   : std_logic_vector(3 downto 0);
  signal m_bvalid  : std_logic_vector(1 downto 0);
  signal m_bready  : std_logic_vector(1 downto 0);
  signal m_araddr  : std_logic_vector(15 downto 0);
  signal m_arvalid : std_logic_vector(1 downto 0);
  signal m_arready : std_logic_vector(1 downto 0);
  signal m_rdata   : std_logic_vector(63 downto 0);
  signal m_rresp   : std_logic_vector(3 downto 0);
  signal m_rvalid  : std_logic_vector(1 downto 0);
  signal m_rready  : std_logic_vector(1 downto 0);
  signal ctrl      : std_logic_vector(31 downto 0);
  signal len       : std_logic_vector(31 downto 0);
  signal drops     : unsigned(31 downto 0);
  signal events    : std_logic_vector(3 downto 0);

  ---------------------------------------------------------------- samples
  signal run         : std_logic;
  signal path_resetn : std_logic;
  signal dropped     : std_logic;
  signal lost        : std_logic;
  signal gen_data    : std_logic_vector(63 downto 0);
  signal gen_valid   : std_logic;
  signal fifo_data   : std_logic_vector(63 downto 0);
  signal fifo_valid  : std_logic;
  signal fifo_ready  : std_logic;
  signal fifo_last   : std_logic;
  signal beat        : unsigned(31 downto 0); -- beats of this packet that have left the FIFO
  signal taken       : unsigned(31 downto 0); -- beats that have gone into the FIFO
  signal gen_valid_q : std_logic;
  signal skid_data   : std_logic_vector(63 downto 0);
  signal skid_valid  : std_logic;
  signal skid_ready  : std_logic;
  signal skid_last   : std_logic;

  ---------------------------------------------------------------- memory
  signal awaddr     : std_logic_vector(31 downto 0);
  signal awlen      : std_logic_vector(7 downto 0);
  signal awvalid    : std_logic;
  signal awready    : std_logic;
  signal wdata      : std_logic_vector(63 downto 0);
  signal wstrb      : std_logic_vector(7 downto 0);
  signal wlast      : std_logic;
  signal wvalid     : std_logic;
  signal wready     : std_logic;
  signal bresp      : std_logic_vector(1 downto 0);
  signal bvalid     : std_logic;
  signal bready     : std_logic;
  signal ram_wvalid : std_logic;
  signal dma_wready : std_logic;

begin

  decode : entity work.axil_decode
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
      m_axil_awaddr  => m_awaddr,
      m_axil_awvalid => m_awvalid,
      m_axil_awready => m_awready,
      m_axil_wdata   => m_wdata,
      m_axil_wstrb   => m_wstrb,
      m_axil_wvalid  => m_wvalid,
      m_axil_wready  => m_wready,
      m_axil_bresp   => m_bresp,
      m_axil_bvalid  => m_bvalid,
      m_axil_bready  => m_bready,
      m_axil_araddr  => m_araddr,
      m_axil_arvalid => m_arvalid,
      m_axil_arready => m_arready,
      m_axil_rdata   => m_rdata,
      m_axil_rresp   => m_rresp,
      m_axil_rvalid  => m_rvalid,
      m_axil_rready  => m_rready
    );

  events <= "000" & lost;

  regs : entity work.axil_regs
    generic map (
      ADDR_W => 12
    )
    port map (
      aclk           => aclk,
      aresetn        => aresetn,
      s_axil_awaddr  => m_awaddr(11 downto 0),
      s_axil_awvalid => m_awvalid(0),
      s_axil_awready => m_awready(0),
      s_axil_wdata   => m_wdata,
      s_axil_wstrb   => m_wstrb,
      s_axil_wvalid  => m_wvalid(0),
      s_axil_wready  => m_wready(0),
      s_axil_bresp   => m_bresp(1 downto 0),
      s_axil_bvalid  => m_bvalid(0),
      s_axil_bready  => m_bready(0),
      s_axil_araddr  => m_araddr(11 downto 0),
      s_axil_arvalid => m_arvalid(0),
      s_axil_arready => m_arready(0),
      s_axil_rdata   => m_rdata(31 downto 0),
      s_axil_rresp   => m_rresp(1 downto 0),
      s_axil_rvalid  => m_rvalid(0),
      s_axil_rready  => m_rready(0),
      ctrl           => ctrl,
      len            => len,
      event_in       => events,
      count_in       => std_logic_vector(drops)
    );

  run         <= ctrl(0);
  path_resetn <= aresetn and run;

  gen : entity work.sample_gen
    port map (
      aclk          => aclk,
      enable        => run,
      gap           => ctrl(15 downto 8),
      m_axis_tdata  => gen_data,
      m_axis_tvalid => gen_valid
    );

  fifo : entity work.axis_fifo
    generic map (
      WIDTH      => 64,
      DEPTH_LOG2 => FIFO_LOG2
    )
    port map (
      aclk          => aclk,
      aresetn       => path_resetn,
      s_axis_tdata  => gen_data,
      s_axis_tvalid => gen_valid,
      dropped       => dropped,
      m_axis_tdata  => fifo_data,
      m_axis_tvalid => fifo_valid,
      m_axis_tready => fifo_ready
    );

  -- TLAST is counted after the FIFO, where no beat can be lost any more. In front of it, one
  -- dropped beat could take the TLAST with it, and the DMA would wait for ever.
  fifo_last <= '1' when unsigned(len) /= 0 and beat = unsigned(len) - 1 else
               '0';

  count_beats : process (aclk)
  begin

    if rising_edge(aclk) then
      if path_resetn = '0' then
        beat <= (others => '0');
      elsif fifo_valid = '1' and fifo_ready = '1' then
        beat <= (others => '0') when fifo_last = '1' else beat + 1;
      end if;
      if aresetn = '0' then
        drops <= (others => '0');
      elsif lost = '1' then
        drops <= drops + 1;
      end if;
    end if;

  end process count_beats;

  -- A beat dropped after the last one of the packet went in is not missed by anybody: the source
  -- runs on until software stops it. Only drops in front of that count as losses.
  count_taken : process (aclk)
  begin

    if rising_edge(aclk) then
      gen_valid_q <= gen_valid and run;
      if path_resetn = '0' then
        taken <= (others => '0');
      elsif gen_valid_q = '1' and dropped = '0' then
        taken <= taken + 1;
      end if;
    end if;

  end process count_taken;

  lost <= '1' when dropped = '1' and (unsigned(len) = 0 or taken < unsigned(len)) else
          '0';

  skid : entity work.axis_skid
    generic map (
      WIDTH => 64
    )
    port map (
      aclk          => aclk,
      aresetn       => path_resetn,
      s_axis_tdata  => fifo_data,
      s_axis_tlast  => fifo_last,
      s_axis_tvalid => fifo_valid,
      s_axis_tready => fifo_ready,
      m_axis_tdata  => skid_data,
      m_axis_tlast  => skid_last,
      m_axis_tvalid => skid_valid,
      m_axis_tready => skid_ready
    );

  dma : entity work.s2mm_dma
    port map (
      aclk           => aclk,
      aresetn        => aresetn,
      s_axil_awaddr  => m_awaddr(7 downto 0),
      s_axil_awvalid => m_awvalid(1),
      s_axil_awready => m_awready(1),
      s_axil_wdata   => m_wdata,
      s_axil_wstrb   => m_wstrb,
      s_axil_wvalid  => m_wvalid(1),
      s_axil_wready  => m_wready(1),
      s_axil_bresp   => m_bresp(3 downto 2),
      s_axil_bvalid  => m_bvalid(1),
      s_axil_bready  => m_bready(1),
      s_axil_araddr  => m_araddr(7 downto 0),
      s_axil_arvalid => m_arvalid(1),
      s_axil_arready => m_arready(1),
      s_axil_rdata   => m_rdata(63 downto 32),
      s_axil_rresp   => m_rresp(3 downto 2),
      s_axil_rvalid  => m_rvalid(1),
      s_axil_rready  => m_rready(1),
      s_axis_tdata   => skid_data,
      s_axis_tlast   => skid_last,
      s_axis_tvalid  => skid_valid,
      s_axis_tready  => skid_ready,
      m_axi_awaddr   => awaddr,
      m_axi_awlen    => awlen,
      m_axi_awsize   => open,
      m_axi_awburst  => open,
      m_axi_awvalid  => awvalid,
      m_axi_awready  => awready,
      m_axi_wdata    => wdata,
      m_axi_wstrb    => wstrb,
      m_axi_wlast    => wlast,
      m_axi_wvalid   => wvalid,
      m_axi_wready   => dma_wready,
      m_axi_bresp    => bresp,
      m_axi_bvalid   => bvalid,
      m_axi_bready   => bready,
      irq            => irq
    );

  ram_wvalid <= wvalid and not mem_busy;
  dma_wready <= wready and not mem_busy;

  ram : entity work.axi_mem
    port map (
      aclk          => aclk,
      aresetn       => aresetn,
      s_axi_awaddr  => awaddr,
      s_axi_awlen   => awlen,
      s_axi_awvalid => awvalid,
      s_axi_awready => awready,
      s_axi_wdata   => wdata,
      s_axi_wstrb   => wstrb,
      s_axi_wlast   => wlast,
      s_axi_wvalid  => ram_wvalid,
      s_axi_wready  => wready,
      s_axi_bresp   => bresp,
      s_axi_bvalid  => bvalid,
      s_axi_bready  => bready,
      s_axi_araddr  => s_axi_araddr,
      s_axi_arlen   => s_axi_arlen,
      s_axi_arvalid => s_axi_arvalid,
      s_axi_arready => s_axi_arready,
      s_axi_rdata   => s_axi_rdata,
      s_axi_rresp   => s_axi_rresp,
      s_axi_rlast   => s_axi_rlast,
      s_axi_rvalid  => s_axi_rvalid,
      s_axi_rready  => s_axi_rready
    );

end architecture rtl;
