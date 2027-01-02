-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Five registers behind an AXI4-Lite interface.
--   0x00 ID      read only
--   0x04 CTRL    read and write, drives ctrl
--   0x08 LEN     read and write, drives len
--   0x0C STATUS  one sticky bit per event input; write 1 to a bit to clear it
--   0x10 COUNT   read only, shows count_in
-- Any other address answers SLVERR and changes nothing.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity axil_regs is
  generic (
    ADDR_W : positive := 8;
    ID     : natural  := 16#46375247#  -- "F7RG"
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
    ctrl           : out   std_logic_vector(31 downto 0);
    len            : out   std_logic_vector(31 downto 0);
    event_in       : in    std_logic_vector(3 downto 0);
    count_in       : in    std_logic_vector(31 downto 0)
  );
end entity axil_regs;

architecture rtl of axil_regs is

  constant OKAY   : std_logic_vector(1 downto 0) := "00";
  constant SLVERR : std_logic_vector(1 downto 0) := "10";

  signal live         : std_logic;  -- '0' in reset, so no ready is high then
  signal aw_full      : std_logic;
  signal w_full       : std_logic;
  signal aw_word      : natural range 0 to 2 ** (ADDR_W - 2) - 1;
  signal w_data       : std_logic_vector(31 downto 0);
  signal w_strb       : std_logic_vector(3 downto 0);
  signal do_write     : std_logic;
  signal status       : std_logic_vector(3 downto 0);
  signal status_clear : std_logic_vector(3 downto 0);

  -- Replace only the bytes whose strobe is '1'.

  function merge (
    old  : std_logic_vector(31 downto 0);
    data : std_logic_vector(31 downto 0);
    strb : std_logic_vector(3 downto 0)
  ) return std_logic_vector is

    variable v : std_logic_vector(31 downto 0) := old;

  begin

    for i in 0 to 3 loop

      if strb(i) = '1' then
        v(8 * i + 7 downto 8 * i) := data(8 * i + 7 downto 8 * i);
      end if;

    end loop;

    return v;

  end function merge;

begin

  live <= aresetn when rising_edge(aclk);

  ---------------------------------------------------------------- write
  -- The address and the data arrive on separate channels, in either order.
  -- Each has its own place to wait until the other one is here.
  s_axil_awready <= live and not aw_full;
  s_axil_wready  <= live and not w_full;
  do_write       <= aw_full and w_full and (not s_axil_bvalid or s_axil_bready);
  status_clear   <= w_data(3 downto 0) when do_write = '1' and aw_word = 3 and w_strb(0) = '1' else
                    (others => '0');

  write_side : process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        aw_full       <= '0';
        w_full        <= '0';
        s_axil_bvalid <= '0';
        ctrl          <= (others => '0');
        len           <= (others => '0');
        status        <= (others => '0');
      else
        if s_axil_awvalid = '1' and s_axil_awready = '1' then
          aw_full <= '1';
          aw_word <= to_integer(unsigned(s_axil_awaddr(ADDR_W - 1 downto 2)));
        end if;
        if s_axil_wvalid = '1' and s_axil_wready = '1' then
          w_full <= '1';
          w_data <= s_axil_wdata;
          w_strb <= s_axil_wstrb;
        end if;

        if s_axil_bready = '1' then
          s_axil_bvalid <= '0';
        end if;
        if do_write = '1' then
          aw_full       <= '0';
          w_full        <= '0';
          s_axil_bvalid <= '1';
          s_axil_bresp  <= OKAY when aw_word <= 4 else SLVERR;

          case aw_word is

            when 1 =>

              ctrl <= merge(ctrl, w_data, w_strb);

            when 2 =>

              len <= merge(len, w_data, w_strb);

            when others =>

              null;

          end case;

        end if;

        -- An event in the same clock as a clear wins, so no event is ever lost.
        status <= (status and not status_clear) or event_in;
      end if;
    end if;

  end process write_side;

  ---------------------------------------------------------------- read
  s_axil_arready <= live and (not s_axil_rvalid or s_axil_rready);

  read_side : process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        s_axil_rvalid <= '0';
      elsif s_axil_arready = '1' then
        s_axil_rvalid <= s_axil_arvalid;
        if s_axil_arvalid = '1' then
          s_axil_rresp <= OKAY;

          case to_integer(unsigned(s_axil_araddr(ADDR_W - 1 downto 2))) is

            when 0 =>

              s_axil_rdata <= std_logic_vector(to_unsigned(ID, 32));

            when 1 =>

              s_axil_rdata <= ctrl;

            when 2 =>

              s_axil_rdata <= len;

            when 3 =>

              s_axil_rdata <= (31 downto 4 => '0') & status;

            when 4 =>

              s_axil_rdata <= count_in;

            when others =>

              s_axil_rdata <= (others => '0');
              s_axil_rresp <= SLVERR;

          end case;

        end if;
      end if;
    end if;

  end process read_side;

end architecture rtl;
