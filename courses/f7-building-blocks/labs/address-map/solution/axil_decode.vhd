-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The smallest useful AXI4-Lite interconnect: one master, two slaves.
-- It compares the address with two ranges and forwards the transaction to the
-- slave that owns it. An address that nobody owns gets DECERR from here.
-- One write and one read can be in progress at a time.
--
-- The two slave ports share the address and data wires. Bit 0 of each valid,
-- ready and response vector belongs to slave 0, bit 1 to slave 1.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity axil_decode is
  generic (
    ADDR_W : positive := 16;
    BASE0  : natural  := 16#0000#;
    BASE1  : natural  := 16#1000#;
    SIZE0  : positive := 12;  -- log2 of the range: 12 is 4 KB
    SIZE1  : positive := 12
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
    m_axil_awaddr  : out   std_logic_vector(ADDR_W - 1 downto 0);
    m_axil_awvalid : out   std_logic_vector(1 downto 0);
    m_axil_awready : in    std_logic_vector(1 downto 0);
    m_axil_wdata   : out   std_logic_vector(31 downto 0);
    m_axil_wstrb   : out   std_logic_vector(3 downto 0);
    m_axil_wvalid  : out   std_logic_vector(1 downto 0);
    m_axil_wready  : in    std_logic_vector(1 downto 0);
    m_axil_bresp   : in    std_logic_vector(3 downto 0);
    m_axil_bvalid  : in    std_logic_vector(1 downto 0);
    m_axil_bready  : out   std_logic_vector(1 downto 0);
    m_axil_araddr  : out   std_logic_vector(ADDR_W - 1 downto 0);
    m_axil_arvalid : out   std_logic_vector(1 downto 0);
    m_axil_arready : in    std_logic_vector(1 downto 0);
    m_axil_rdata   : in    std_logic_vector(63 downto 0);
    m_axil_rresp   : in    std_logic_vector(3 downto 0);
    m_axil_rvalid  : in    std_logic_vector(1 downto 0);
    m_axil_rready  : out   std_logic_vector(1 downto 0)
  );
end entity axil_decode;

architecture rtl of axil_decode is

  constant DECERR : std_logic_vector(1 downto 0) := "11";

  -- Which slave owns this address? One bit each; "00" means a hole in the map.

  function owner (
    addr : std_logic_vector
  ) return std_logic_vector is

    variable a : unsigned(ADDR_W - 1 downto 0) := unsigned(addr);
    variable v : std_logic_vector(1 downto 0)  := "00";

  begin

    if a(ADDR_W - 1 downto SIZE0) = BASE0 / 2 ** SIZE0 then
      v(0) := '1';
    end if;

    if a(ADDR_W - 1 downto SIZE1) = BASE1 / 2 ** SIZE1 then
      v(1) := '1';
    end if;

    return v;

  end function owner;

  signal live    : std_logic;
  signal aw_full : std_logic;
  signal w_full  : std_logic;
  signal w_sent  : std_logic;  -- the transaction has been passed on
  signal w_sel   : std_logic_vector(1 downto 0);
  signal ar_full : std_logic;
  signal r_sent  : std_logic;
  signal r_sel   : std_logic_vector(1 downto 0);

begin

  live <= aresetn when rising_edge(aclk);

  ---------------------------------------------------------------- write
  s_axil_awready <= live and not aw_full;
  s_axil_wready  <= live and not w_full;
  w_sel          <= owner(m_axil_awaddr);
  m_axil_bready  <= w_sel when w_sent = '1' and s_axil_bvalid = '0' else
                    "00";

  write_side : process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        aw_full        <= '0';
        w_full         <= '0';
        w_sent         <= '0';
        m_axil_awvalid <= "00";
        m_axil_wvalid  <= "00";
        s_axil_bvalid  <= '0';
      else
        if s_axil_awvalid = '1' and s_axil_awready = '1' then
          aw_full       <= '1';
          m_axil_awaddr <= s_axil_awaddr;
        end if;
        if s_axil_wvalid = '1' and s_axil_wready = '1' then
          w_full       <= '1';
          m_axil_wdata <= s_axil_wdata;
          m_axil_wstrb <= s_axil_wstrb;
        end if;

        m_axil_awvalid <= m_axil_awvalid and not m_axil_awready;
        m_axil_wvalid  <= m_axil_wvalid and not m_axil_wready;

        if aw_full = '1' and w_full = '1' and w_sent = '0' then
          w_sent         <= '1';
          m_axil_awvalid <= w_sel;
          m_axil_wvalid  <= w_sel;
          if w_sel = "00" then                     -- a hole: answer it here
            s_axil_bvalid <= '1';
            s_axil_bresp  <= DECERR;
          end if;
        end if;
        if (m_axil_bvalid and m_axil_bready) /= "00" then
          s_axil_bvalid <= '1';
          s_axil_bresp  <= m_axil_bresp(3 downto 2) when w_sel(1) = '1' else
                           m_axil_bresp(1 downto 0);
        end if;
        if s_axil_bvalid = '1' and s_axil_bready = '1' then
          s_axil_bvalid <= '0';
          aw_full       <= '0';
          w_full        <= '0';
          w_sent        <= '0';
        end if;
      end if;
    end if;

  end process write_side;

  ---------------------------------------------------------------- read
  s_axil_arready <= live and not ar_full;
  r_sel          <= owner(m_axil_araddr);
  m_axil_rready  <= r_sel when r_sent = '1' and s_axil_rvalid = '0' else
                    "00";

  read_side : process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        ar_full        <= '0';
        r_sent         <= '0';
        m_axil_arvalid <= "00";
        s_axil_rvalid  <= '0';
      else
        if s_axil_arvalid = '1' and s_axil_arready = '1' then
          ar_full       <= '1';
          m_axil_araddr <= s_axil_araddr;
        end if;

        m_axil_arvalid <= m_axil_arvalid and not m_axil_arready;

        if ar_full = '1' and r_sent = '0' then
          r_sent         <= '1';
          m_axil_arvalid <= r_sel;
          if r_sel = "00" then                     -- a hole: answer it here
            s_axil_rvalid <= '1';
            s_axil_rresp  <= DECERR;
            s_axil_rdata  <= (others => '0');
          end if;
        end if;
        if (m_axil_rvalid and m_axil_rready) /= "00" then
          s_axil_rvalid <= '1';
          s_axil_rresp  <= m_axil_rresp(3 downto 2) when r_sel(1) = '1' else
                           m_axil_rresp(1 downto 0);
          s_axil_rdata  <= m_axil_rdata(63 downto 32) when r_sel(1) = '1' else
                           m_axil_rdata(31 downto 0);
        end if;
        if s_axil_rvalid = '1' and s_axil_rready = '1' then
          s_axil_rvalid <= '0';
          ar_full       <= '0';
          r_sent        <= '0';
        end if;
      end if;
    end if;

  end process read_side;

end architecture rtl;
