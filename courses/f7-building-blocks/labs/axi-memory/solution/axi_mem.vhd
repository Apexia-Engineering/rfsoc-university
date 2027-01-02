-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A memory behind an AXI4 interface, like AMD's AXI BRAM Controller with its RAM.
-- 64 bits wide, INCR bursts of 1 to 256 beats, one ID, responses in order.
-- LATENCY delays every read by that many clocks, the way DDR does, but the delay
-- is a pipeline: up to 8 reads can be waiting at once.
-- An address past the end of the memory answers SLVERR.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity axi_mem is
  generic (
    DEPTH_LOG2 : positive := 12; -- 2^12 words of 8 bytes: 32 KB
    LATENCY    : positive := 1   -- clocks, 1 or more
  );
  port (
    aclk          : in    std_logic;
    aresetn       : in    std_logic;
    s_axi_awaddr  : in    std_logic_vector(31 downto 0);
    s_axi_awlen   : in    std_logic_vector(7 downto 0); -- beats minus one
    s_axi_awvalid : in    std_logic;
    s_axi_awready : out   std_logic;
    s_axi_wdata   : in    std_logic_vector(63 downto 0);
    s_axi_wstrb   : in    std_logic_vector(7 downto 0);
    s_axi_wlast   : in    std_logic;
    s_axi_wvalid  : in    std_logic;
    s_axi_wready  : out   std_logic;
    s_axi_bresp   : out   std_logic_vector(1 downto 0);
    s_axi_bvalid  : out   std_logic;
    s_axi_bready  : in    std_logic;
    s_axi_araddr  : in    std_logic_vector(31 downto 0);
    s_axi_arlen   : in    std_logic_vector(7 downto 0); -- beats minus one
    s_axi_arvalid : in    std_logic;
    s_axi_arready : out   std_logic;
    s_axi_rdata   : out   std_logic_vector(63 downto 0);
    s_axi_rresp   : out   std_logic_vector(1 downto 0);
    s_axi_rlast   : out   std_logic;
    s_axi_rvalid  : out   std_logic;
    s_axi_rready  : in    std_logic
  );
end entity axi_mem;

architecture rtl of axi_mem is

  constant OKAY   : std_logic_vector(1 downto 0) := "00";
  constant SLVERR : std_logic_vector(1 downto 0) := "10";

  type mem_t is array(0 to 2 ** DEPTH_LOG2 - 1) of std_logic_vector(63 downto 0);

  type word_q_t is array(0 to 7) of unsigned(DEPTH_LOG2 - 1 downto 0);

  type len_q_t is array(0 to 7) of unsigned(7 downto 0);

  type due_q_t is array(0 to 7) of unsigned(15 downto 0);

  signal mem  : mem_t;
  signal live : std_logic;

  ---------------------------------------------------------------- write
  signal aw_full : std_logic;
  signal aw_bad  : std_logic;
  signal aw_word : unsigned(DEPTH_LOG2 - 1 downto 0);
  signal aw_len  : unsigned(7 downto 0);
  signal w_busy  : std_logic;
  signal w_bad   : std_logic;
  signal w_word  : unsigned(DEPTH_LOG2 - 1 downto 0);
  signal w_left  : unsigned(7 downto 0);
  signal w_take  : std_logic;
  signal w_end   : std_logic;
  signal w_load  : std_logic;

  ---------------------------------------------------------------- read
  signal q_word    : word_q_t;
  signal q_len     : len_q_t;
  signal q_due     : due_q_t;
  signal q_bad     : std_logic_vector(0 to 7);
  signal q_wr      : unsigned(2 downto 0);
  signal q_rd      : unsigned(2 downto 0);
  signal q_count   : natural range 0 to 8;
  signal now_count : unsigned(15 downto 0);
  signal wait_left : unsigned(15 downto 0);
  signal due       : std_logic;
  signal ar_take   : std_logic;
  signal r_busy    : std_logic;
  signal r_bad     : std_logic;
  signal r_word    : unsigned(DEPTH_LOG2 - 1 downto 0);
  signal r_left    : unsigned(7 downto 0);
  signal r_step    : std_logic;
  signal r_end     : std_logic;
  signal r_load    : std_logic;

begin

  live <= aresetn when rising_edge(aclk);

  -- One address can wait while the burst before it is still moving.
  s_axi_awready <= live and not aw_full;
  s_axi_wready  <= w_busy and not (s_axi_bvalid and not s_axi_bready);
  w_take        <= s_axi_wvalid and s_axi_wready;
  w_end         <= '1' when w_take = '1' and w_left = 0 else
                   '0';
  w_load        <= aw_full and (not w_busy or w_end);

  write_side : process (aclk)
  begin

    if rising_edge(aclk) then
      if w_take = '1' and w_bad = '0' then

        for i in 0 to 7 loop

          if s_axi_wstrb(i) = '1' then
            mem(to_integer(w_word))(8 * i + 7 downto 8 * i) <= s_axi_wdata(8 * i + 7 downto 8 * i);
          end if;

        end loop;

      end if;

      if aresetn = '0' then
        aw_full      <= '0';
        w_busy       <= '0';
        s_axi_bvalid <= '0';
      else
        if w_load = '1' then
          aw_full <= '0';
        end if;
        if s_axi_awvalid = '1' and s_axi_awready = '1' then
          aw_full <= '1';
          aw_word <= unsigned(s_axi_awaddr(DEPTH_LOG2 + 2 downto 3));
          aw_len  <= unsigned(s_axi_awlen);
          aw_bad  <= '0' when unsigned(s_axi_awaddr(31 downto DEPTH_LOG2 + 3)) = 0 else '1';
        end if;

        if w_take = '1' then
          w_word <= w_word + 1;
          w_left <= w_left - 1;
        end if;
        if w_end = '1' then
          w_busy <= '0';
        end if;
        if w_load = '1' then
          w_busy <= '1';
          w_word <= aw_word;
          w_left <= aw_len;                -- AWLEN is already beats minus one
          w_bad  <= aw_bad;
        end if;

        if s_axi_bready = '1' then
          s_axi_bvalid <= '0';
        end if;
        if w_end = '1' then
          s_axi_bvalid <= '1';
          s_axi_bresp  <= SLVERR when w_bad = '1' else OKAY;
        end if;
      end if;
    end if;

  end process write_side;

  -- Each address is queued with the clock number at which its data is due.
  s_axi_arready <= '1' when live = '1' and q_count < 8 else
                   '0';
  ar_take       <= s_axi_arvalid and s_axi_arready;
  wait_left     <= q_due(to_integer(q_rd)) - now_count;
  due           <= '1' when q_count /= 0 and (wait_left = 0 or wait_left(15) = '1') else -- now, or already past
                   '0';
  r_step        <= r_busy and (not s_axi_rvalid or s_axi_rready);                        -- fetch the next beat
  r_end         <= '1' when r_step = '1' and r_left = 0 else
                   '0';
  r_load        <= due and (not r_busy or r_end);

  read_side : process (aclk)
  begin

    if rising_edge(aclk) then
      if r_step = '1' then
        s_axi_rdata <= mem(to_integer(r_word)) when r_bad = '0' else (others => '0');
      end if;

      if aresetn = '0' then
        now_count    <= (others => '0');
        q_wr         <= (others => '0');
        q_rd         <= (others => '0');
        q_count      <= 0;
        r_busy       <= '0';
        s_axi_rvalid <= '0';
      else
        now_count <= now_count + 1;
        if ar_take = '1' then
          q_word(to_integer(q_wr)) <= unsigned(s_axi_araddr(DEPTH_LOG2 + 2 downto 3));
          q_len(to_integer(q_wr))  <= unsigned(s_axi_arlen);
          q_bad(to_integer(q_wr))  <= '0' when unsigned(s_axi_araddr(31 downto DEPTH_LOG2 + 3)) = 0 else '1';
          q_due(to_integer(q_wr))  <= now_count + LATENCY;
          q_wr                     <= q_wr + 1;
        end if;
        if ar_take = '1' and r_load = '0' then
          q_count <= q_count + 1;
        elsif ar_take = '0' and r_load = '1' then
          q_count <= q_count - 1;
        end if;

        if r_step = '1' then
          r_word <= r_word + 1;
          r_left <= r_left - 1;
        end if;
        if r_end = '1' then
          r_busy <= '0';
        end if;
        if r_load = '1' then
          r_busy <= '1';
          r_word <= q_word(to_integer(q_rd));
          r_left <= q_len(to_integer(q_rd));  -- ARLEN is already beats minus one
          r_bad  <= q_bad(to_integer(q_rd));
          q_rd   <= q_rd + 1;
        end if;

        if s_axi_rready = '1' then
          s_axi_rvalid <= '0';
        end if;
        if r_step = '1' then
          s_axi_rvalid <= '1';
          s_axi_rlast  <= '1' when r_left = 0 else '0';
          s_axi_rresp  <= SLVERR when r_bad = '1' else OKAY;
        end if;
      end if;
    end if;

  end process read_side;

end architecture rtl;
