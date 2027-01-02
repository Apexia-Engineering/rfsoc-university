-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A stream-to-memory DMA engine, small enough to read in one sitting.
--
-- It takes one packet from a 64-bit AXI4-Stream and writes it to memory as AXI4
-- bursts. Its registers sit at the offsets, and mean what PG021 says they mean,
-- for the S2MM channel of AMD's AXI DMA in direct register mode:
--   0x30 DMACR   bit 0 run, bit 2 reset, bit 12 and 14 interrupt enables
--   0x34 DMASR   bit 0 halted, 1 idle, 4 internal, 5 slave, 6 decode error,
--                12 done and 14 error interrupt (write 1 to clear)
--   0x48 DA      destination address
--   0x58 LENGTH  write: size of the buffer in bytes, and start. Read: bytes received
-- This is a teaching model, not AMD's core. Whole 8-byte beats only, no TKEEP.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity s2mm_dma is
  generic (
    MAX_BURST : positive range 1 to 16 := 16 -- beats per burst, a power of two
  );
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
    s_axis_tdata   : in    std_logic_vector(63 downto 0);
    s_axis_tlast   : in    std_logic;
    s_axis_tvalid  : in    std_logic;
    s_axis_tready  : out   std_logic;
    m_axi_awaddr   : out   std_logic_vector(31 downto 0);
    m_axi_awlen    : out   std_logic_vector(7 downto 0); -- beats minus one
    m_axi_awsize   : out   std_logic_vector(2 downto 0);
    m_axi_awburst  : out   std_logic_vector(1 downto 0);
    m_axi_awvalid  : out   std_logic;
    m_axi_awready  : in    std_logic;
    m_axi_wdata    : out   std_logic_vector(63 downto 0);
    m_axi_wstrb    : out   std_logic_vector(7 downto 0);
    m_axi_wlast    : out   std_logic;
    m_axi_wvalid   : out   std_logic;
    m_axi_wready   : in    std_logic;
    m_axi_bresp    : in    std_logic_vector(1 downto 0);
    m_axi_bvalid   : in    std_logic;
    m_axi_bready   : out   std_logic;
    irq            : out   std_logic
  );
end entity s2mm_dma;

architecture rtl of s2mm_dma is

  ---------------------------------------------------------------- registers
  signal wr_en   : std_logic;
  signal wr_addr : std_logic_vector(7 downto 0);
  signal wr_data : std_logic_vector(31 downto 0);
  signal wr_err  : std_logic;
  signal rd_addr : std_logic_vector(7 downto 0);
  signal rd_data : std_logic_vector(31 downto 0);
  signal rd_err  : std_logic;

  signal run     : std_logic;             -- DMACR
  signal flush   : std_logic;
  signal ioc_en  : std_logic;
  signal err_en  : std_logic;
  signal idle    : std_logic;             -- DMASR
  signal int_err : std_logic;
  signal slv_err : std_logic;
  signal dec_err : std_logic;
  signal ioc_irq : std_logic;
  signal err_irq : std_logic;
  signal dest    : unsigned(31 downto 0);
  signal length  : unsigned(22 downto 0); -- in beats
  signal active  : std_logic;             -- a transfer is in progress
  signal failed  : std_logic;
  signal quiet   : std_logic;
  signal start   : std_logic;

  ---------------------------------------------------------------- stream side
  -- Beats go into a 64-deep FIFO. Each time a burst is complete, its length goes
  -- into a small queue, so the memory side only starts bursts whose data is all here.

  type fifo_t is array(0 to 63) of std_logic_vector(63 downto 0);

  type queue_t is array(0 to 3) of unsigned(3 downto 0);

  signal fifo       : fifo_t;
  signal fifo_wr    : unsigned(5 downto 0);
  signal fifo_rd    : unsigned(5 downto 0);
  signal fifo_count : natural range 0 to 64;
  signal queue      : queue_t;
  signal q_wr       : unsigned(1 downto 0);
  signal q_rd       : unsigned(1 downto 0);
  signal q_count    : natural range 0 to 4;
  signal left       : unsigned(22 downto 0); -- beats of buffer left
  signal got        : unsigned(22 downto 0); -- beats taken
  signal in_addr    : unsigned(28 downto 0); -- where the next beat will land, / 8
  signal in_burst   : unsigned(3 downto 0);  -- beats already in this burst
  signal in_done    : std_logic;             -- TLAST has arrived
  signal take       : std_logic;
  signal end_burst  : std_logic;

  ---------------------------------------------------------------- memory side
  signal out_addr : unsigned(28 downto 0);
  signal w_left   : unsigned(3 downto 0);
  signal pending  : natural range 0 to 7; -- bursts with no response yet
  signal pop      : std_logic;
  signal load     : std_logic;

begin

  regs : entity work.axil_bus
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

  failed <= int_err or slv_err or dec_err;
  start  <= '1' when wr_en = '1' and wr_addr = x"58" and unsigned(wr_data(25 downto 3)) /= 0 and run = '1' and
                     active = '0' and flush = '0' else
            '0';
  irq    <= (ioc_irq and ioc_en) or (err_irq and err_en);
  wr_err <= '0' when wr_addr = x"30" or wr_addr = x"34" or wr_addr = x"48" or wr_addr = x"58" else
            '1';

  read_mux : process (all)
  begin

    rd_err  <= '0';
    rd_data <= (others => '0');

    case rd_addr is

      when x"30" =>

        rd_data(0)  <= run;
        rd_data(1)  <= '1';
        rd_data(2)  <= flush;
        rd_data(12) <= ioc_en;
        rd_data(14) <= err_en;

      when x"34" =>

        rd_data(0)  <= not run and not active;
        rd_data(1)  <= idle;
        rd_data(4)  <= int_err;
        rd_data(5)  <= slv_err;
        rd_data(6)  <= dec_err;
        rd_data(12) <= ioc_irq;
        rd_data(14) <= err_irq;

      when x"48" =>

        rd_data <= std_logic_vector(dest);

      when x"58" =>

        rd_data(25 downto 3) <= std_logic_vector(length);

      when others =>

        rd_err <= '1';

    end case;

  end process read_mux;

  s_axis_tready <= '1' when active = '1' and in_done = '0' and failed = '0' and flush = '0' and left /= 0 and
                            fifo_count < 64 and q_count < 4 else
                   '0';
  take          <= s_axis_tvalid and s_axis_tready;

  -- A burst ends at the last beat of the packet, at the last beat of the buffer, at
  -- MAX_BURST beats, or at the last beat before a 4 KB boundary, whichever comes first.
  -- Your code: this line knows only one of the four reasons. Add the other three.
  -- in_addr counts 8-byte beats, so think about which of its bits say "last beat of a page".
  end_burst <= '1' when in_burst = MAX_BURST - 1 else
               '0';

  m_axi_awsize  <= "011"; -- 2^3 = 8 bytes per beat
  m_axi_awburst <= "01";  -- INCR
  m_axi_wstrb   <= x"FF";
  m_axi_wdata   <= fifo(to_integer(fifo_rd));
  m_axi_wlast   <= '1' when w_left = 0 else
                   '0';
  m_axi_bready  <= '1';
  pop           <= m_axi_wvalid and m_axi_wready;
  load          <= '1' when q_count /= 0 and pending /= 7 and (m_axi_awvalid = '0' or m_axi_awready = '1') and
                            (m_axi_wvalid = '0' or (pop = '1' and m_axi_wlast = '1')) else
                   '0';
  quiet         <= '1' when q_count = 0 and m_axi_awvalid = '0' and m_axi_wvalid = '0' and pending = 0 else
                   '0';

  engine : process (aclk)
  begin

    if rising_edge(aclk) then
      if take = '1' then
        fifo(to_integer(fifo_wr)) <= s_axis_tdata;
        if end_burst = '1' then
          queue(to_integer(q_wr)) <= in_burst;
        end if;
      end if;

      if aresetn = '0' or (flush = '1' and quiet = '1') then
        run           <= '0';
        flush         <= '0';
        ioc_en        <= '0';
        err_en        <= '0';
        idle          <= '0';
        int_err       <= '0';
        slv_err       <= '0';
        dec_err       <= '0';
        ioc_irq       <= '0';
        err_irq       <= '0';
        active        <= '0';
        in_done       <= '0';
        dest          <= (others => '0');
        length        <= (others => '0');
        left          <= (others => '0');
        got           <= (others => '0');
        fifo_wr       <= (others => '0');
        fifo_rd       <= (others => '0');
        fifo_count    <= 0;
        q_wr          <= (others => '0');
        q_rd          <= (others => '0');
        q_count       <= 0;
        in_burst      <= (others => '0');
        m_axi_awvalid <= '0';
        m_axi_wvalid  <= '0';
        pending       <= 0;
      else
        -- ---- register writes
        if wr_en = '1' then

          case wr_addr is

            when x"30" =>

              run    <= wr_data(0);
              ioc_en <= wr_data(12);
              err_en <= wr_data(14);
              if wr_data(2) = '1' then
                flush <= '1';
              end if;

            when x"34" =>

              if wr_data(12) = '1' then
                ioc_irq <= '0';
              end if;
              if wr_data(14) = '1' then
                err_irq <= '0';
              end if;

            when x"48" =>

              dest <= unsigned(wr_data);

            when others =>

              null;

          end case;

        end if;
        if start = '1' then
          active   <= '1';
          idle     <= '0';
          in_done  <= '0';
          left     <= unsigned(wr_data(25 downto 3));
          got      <= (others => '0');
          in_burst <= (others => '0');
          in_addr  <= dest(31 downto 3);
          out_addr <= dest(31 downto 3);
        end if;

        -- ---- stream side
        if take = '1' then
          fifo_wr <= fifo_wr + 1;
          left    <= left - 1;
          got     <= got + 1;
          in_addr <= in_addr + 1;
          if s_axis_tlast = '1' then
            in_done <= '1';
          end if;
          if end_burst = '1' then
            in_burst <= (others => '0');
            q_wr     <= q_wr + 1;
          else
            in_burst <= in_burst + 1;
          end if;
        end if;
        -- The buffer is full, TLAST has not come, and there is more: the packet is too long.
        if active = '1' and in_done = '0' and left = 0 and s_axis_tvalid = '1' then
          int_err <= '1';
        end if;

        -- ---- memory side
        if load = '1' then
          m_axi_awvalid <= '1';
          m_axi_awaddr  <= std_logic_vector(out_addr) & "000";
          m_axi_awlen   <= x"0" & std_logic_vector(queue(to_integer(q_rd)));
          out_addr      <= out_addr + queue(to_integer(q_rd)) + 1;
          m_axi_wvalid  <= '1';
          w_left        <= queue(to_integer(q_rd));
          q_rd          <= q_rd + 1;
        else
          if m_axi_awready = '1' then
            m_axi_awvalid <= '0';
          end if;
          if pop = '1' then
            w_left <= w_left - 1;
            if m_axi_wlast = '1' then
              m_axi_wvalid <= '0';
            end if;
          end if;
        end if;
        if pop = '1' then
          fifo_rd <= fifo_rd + 1;
        end if;
        if m_axi_bvalid = '1' and m_axi_bresp = "10" then
          slv_err <= '1';
        end if;
        if m_axi_bvalid = '1' and m_axi_bresp = "11" then
          dec_err <= '1';
        end if;

        if take = '1' and pop = '0' then
          fifo_count <= fifo_count + 1;
        elsif take = '0' and pop = '1' then
          fifo_count <= fifo_count - 1;
        end if;
        if (take and end_burst) = '1' and load = '0' then
          q_count <= q_count + 1;
        elsif (take and end_burst) = '0' and load = '1' then
          q_count <= q_count - 1;
        end if;
        if load = '1' and m_axi_bvalid = '0' then
          pending <= pending + 1;
        elsif load = '0' and m_axi_bvalid = '1' then
          pending <= pending - 1;
        end if;

        -- ---- the end of a transfer
        if active = '1' and quiet = '1' and (in_done = '1' or failed = '1') then
          active <= '0';
          length <= got;
          if failed = '1' then
            run     <= '0';
            err_irq <= '1';
          else
            idle    <= '1';
            ioc_irq <= '1';
          end if;
        end if;
      end if;
    end if;

  end process engine;

end architecture rtl;
