-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- axil_guard: one AXI4-Lite port in, two out, and always an answer.
-- RFSoC University, 120 module 6.
--
--   address hits port 0 or 1    forwarded, and the peripheral's answer comes back
--   address hits neither        DECERR at once, and no peripheral sees anything
--   peripheral stays silent     SLVERR after TIMEOUT clocks. The port is then blocked
--                               until reset: every later access gets SLVERR at once
--
-- A port is BASEn, and 2**BITSn bytes long. One transaction at a time; a write waits
-- until its address and its data are both there.
--
-- A VALID that a silent peripheral never took stays high, because AXI does not
-- allow the source to withdraw it. That is why a blocked port needs a reset.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity axil_guard is
  generic (
    ADDR_W  : positive := 16;
    BASE0   : natural  := 0;
    BITS0   : natural  := 12;
    BASE1   : natural  := 8192;
    BITS1   : natural  := 13;
    TIMEOUT : positive := 32
  );
  port (
    aclk    : in    std_logic;
    aresetn : in    std_logic;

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

    -- bit 0 (and the low half of a bus) is port 0, bit 1 (and the high half) is port 1
    -- m_axil_addr is both the write and the read address: there is only one transaction
    m_axil_addr    : out   std_logic_vector(2 * ADDR_W - 1 downto 0);
    m_axil_wdata   : out   std_logic_vector(63 downto 0);
    m_axil_wstrb   : out   std_logic_vector(7 downto 0);
    m_axil_awvalid : out   std_logic_vector(1 downto 0);
    m_axil_awready : in    std_logic_vector(1 downto 0);
    m_axil_wvalid  : out   std_logic_vector(1 downto 0);
    m_axil_wready  : in    std_logic_vector(1 downto 0);
    m_axil_bresp   : in    std_logic_vector(3 downto 0);
    m_axil_bvalid  : in    std_logic_vector(1 downto 0);
    m_axil_bready  : out   std_logic_vector(1 downto 0);
    m_axil_arvalid : out   std_logic_vector(1 downto 0);
    m_axil_arready : in    std_logic_vector(1 downto 0);
    m_axil_rdata   : in    std_logic_vector(63 downto 0);
    m_axil_rresp   : in    std_logic_vector(3 downto 0);
    m_axil_rvalid  : in    std_logic_vector(1 downto 0);
    m_axil_rready  : out   std_logic_vector(1 downto 0);

    blocked : out   std_logic_vector(1 downto 0)
  );
end entity axil_guard;

architecture rtl of axil_guard is

  constant SLVERR : std_logic_vector(1 downto 0) := "10";
  constant DECERR : std_logic_vector(1 downto 0) := "11"; -- OKAY is "00"
  constant NONE   : std_logic_vector(1 downto 0) := "00";

  type state_t is (idle, waiting, answer);

  signal state     : state_t;
  signal writing   : std_logic;
  signal sel       : std_logic_vector(1 downto 0); -- which port the open transaction went to
  signal resp      : std_logic_vector(1 downto 0);
  signal take_wr   : std_logic;
  signal take_rd   : std_logic;
  signal new_addr  : unsigned(ADDR_W - 1 downto 0);
  signal hit       : std_logic_vector(1 downto 0);
  signal go        : std_logic_vector(1 downto 0);
  signal done      : std_logic_vector(1 downto 0);
  signal timed_out : std_logic;
  signal waited    : natural range 0 to TIMEOUT;   -- clocks spent waiting in the open transaction

begin

  -- ---------------------------------------------------------------- accept one transaction
  take_wr        <= s_axil_awvalid and s_axil_wvalid when state = idle else
                    '0';
  take_rd        <= s_axil_arvalid and not take_wr when state = idle else
                    '0';
  s_axil_awready <= take_wr;
  s_axil_wready  <= take_wr;
  s_axil_arready <= take_rd;

  -- ---------------------------------------------------------------- decode: only the upper bits
  new_addr <= unsigned(s_axil_awaddr) when take_wr = '1' else
              unsigned(s_axil_araddr);
  hit(0)   <= '1' when shift_right(new_addr, BITS0) = BASE0 / 2 ** BITS0 else
              '0';
  hit(1)   <= '1' when shift_right(new_addr, BITS1) = BASE1 / 2 ** BITS1 else
              '0';
  go       <= hit and not blocked;

  -- ---------------------------------------------------------------- the peripheral's answer
  done          <= sel and m_axil_bvalid when writing = '1' else
                   sel and m_axil_rvalid;
  m_axil_bready <= sel when state = waiting and writing = '1' else
                   NONE;
  m_axil_rready <= sel when state = waiting and writing = '0' else
                   NONE;

  -- ---------------------------------------------------------------- the guard
  timed_out <= '1' when state = waiting and waited = TIMEOUT - 1 else
               '0';

  process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        waited  <= 0;
        blocked <= NONE;
      else
        if state = waiting then
          waited <= waited + 1;
        else
          waited <= 0;
        end if;
        if timed_out = '1' and done = NONE then
          blocked <= blocked or sel;
        end if;
      end if;
    end if;

  end process;

  -- ---------------------------------------------------------------- the transaction
  process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        state          <= idle;
        m_axil_awvalid <= NONE;
        m_axil_wvalid  <= NONE;
        m_axil_arvalid <= NONE;
      else
        -- a VALID drops when its READY has answered it, and for no other reason
        m_axil_awvalid <= m_axil_awvalid and not m_axil_awready;
        m_axil_wvalid  <= m_axil_wvalid and not m_axil_wready;
        m_axil_arvalid <= m_axil_arvalid and not m_axil_arready;

        case state is

          when idle =>

            if take_wr = '1' or take_rd = '1' then
              writing      <= take_wr;
              s_axil_rdata <= x"DEADDEAD";                                                             -- what a failed read returns
              sel          <= go;
              if go(0) = '1' then                                                                      -- a port's bus moves only when the port is used
                m_axil_addr(ADDR_W - 1 downto 0) <= std_logic_vector(new_addr);
                m_axil_wdata(31 downto 0)        <= s_axil_wdata;
                m_axil_wstrb(3 downto 0)         <= s_axil_wstrb;
              end if;
              if go(1) = '1' then
                m_axil_addr(2 * ADDR_W - 1 downto ADDR_W) <= std_logic_vector(new_addr);
                m_axil_wdata(63 downto 32)                <= s_axil_wdata;
                m_axil_wstrb(7 downto 4)                  <= s_axil_wstrb;
              end if;
              if go /= NONE then
                if take_wr = '1' then
                  m_axil_awvalid <= m_axil_awvalid or go;
                  m_axil_wvalid  <= m_axil_wvalid or go;
                else
                  m_axil_arvalid <= m_axil_arvalid or go;
                end if;
                state <= waiting;
              else
                resp  <= DECERR when hit = NONE else
                         SLVERR;
                state <= answer;
              end if;
            end if;

          when waiting =>

            if done /= NONE then
              if writing = '0' then
                s_axil_rdata <= m_axil_rdata(63 downto 32) when sel(1) = '1' else
                                m_axil_rdata(31 downto 0);
                resp         <= m_axil_rresp(3 downto 2) when sel(1) = '1' else
                                m_axil_rresp(1 downto 0);
              else
                resp <= m_axil_bresp(3 downto 2) when sel(1) = '1' else
                        m_axil_bresp(1 downto 0);
              end if;
              state <= answer;
            elsif timed_out = '1' then
              resp  <= SLVERR;
              state <= answer;
            end if;

          when answer =>

            if (writing = '1' and s_axil_bready = '1') or (writing = '0' and s_axil_rready = '1') then
              state <= idle;
            end if;

        end case;

      end if;
    end if;

  end process;

  s_axil_bvalid <= writing when state = answer else
                   '0';
  s_axil_rvalid <= not writing when state = answer else
                   '0';
  s_axil_bresp  <= resp;
  s_axil_rresp  <= resp;

end architecture rtl;
