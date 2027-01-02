-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Reads every word of the IN buffer, conjugates it, and writes it to the same place in OUT.
-- A word is one complex sample: I in bits 15 to 0, Q in bits 31 to 16, both signed.
--
-- A rising edge on `start` begins a run. `busy` is high during it, and `done` from its end until the
-- next start. `cycles` is how many clocks the run took.
--
-- Timing of the IN buffer: rd_data shows the word at rd_addr TWO clocks after the edge that put
-- the address out. The result then goes through one register here.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity conj_worker is
  port (
    clk     : in    std_logic;
    resetn  : in    std_logic;
    start   : in    std_logic;
    busy    : out   std_logic;
    done    : out   std_logic;
    cycles  : out   unsigned(15 downto 0);
    rd_addr : out   unsigned(9 downto 0);
    rd_data : in    std_logic_vector(31 downto 0);
    wr_en   : out   std_logic;
    wr_addr : out   unsigned(9 downto 0);
    wr_data : out   std_logic_vector(31 downto 0)
  );
end entity conj_worker;

architecture rtl of conj_worker is

  constant LATENCY : positive := 3; -- two for the RAM, one for the result register

  type addr_pipe_t is array(natural range <>) of unsigned(9 downto 0);

  signal start_q : std_logic                      := '0';
  signal running : std_logic                      := '0'; -- addresses are going out
  signal active  : std_logic                      := '0'; -- from start to the last write
  signal addr    : unsigned(9 downto 0)           := (others => '0');
  signal count   : unsigned(15 downto 0)          := (others => '0');
  signal valid_d : std_logic_vector(1 to LATENCY) := (others => '0');
  signal addr_d  : addr_pipe_t(1 to LATENCY)      := (others => (others => '0'));

begin

  busy    <= active;
  cycles  <= count;
  rd_addr <= addr;

  control : process (clk)
  begin

    if rising_edge(clk) then
      start_q <= start;
      if resetn = '0' then
        running <= '0';
        active  <= '0';
        done    <= '0';
        addr    <= (others => '0');
        count   <= (others => '0');
      elsif start = '1' and start_q = '0' and active = '0' then
        running <= '1';
        active  <= '1';
        done    <= '0';
        addr    <= (others => '0');
        count   <= (others => '0');
      elsif active = '1' then
        count <= count + 1;
        if running = '1' then
          addr <= addr + 1;
          if addr = 1023 then
            running <= '0';
          end if;
        end if;
        if wr_en = '1' and wr_addr = 1023 then
          active <= '0';
          done   <= '1';
        end if;
      end if;
    end if;

  end process control;

  -- I stays as it is, Q changes sign. -32768 has no positive twin in 16 bits, so it becomes 32767.
  result : process (clk)
  begin

    if rising_edge(clk) then
      wr_data(15 downto 0) <= rd_data(15 downto 0);
      if rd_data(31 downto 16) = x"8000" then
        wr_data(31 downto 16) <= x"7FFF";
      else
        wr_data(31 downto 16) <= std_logic_vector(-signed(rd_data(31 downto 16)));
      end if;
    end if;

  end process result;

  -- This version waits for the result register and forgets the RAM. Run the tests, look at what
  -- lands where, and make the address and its valid bit wait exactly as long as the data does.
  align : process (clk)
  begin

    if rising_edge(clk) then
      addr_d <= addr & addr_d(1 to LATENCY - 1);
      if resetn = '0' then
        valid_d <= (others => '0');
      else
        valid_d <= running & valid_d(1 to LATENCY - 1);
      end if;
    end if;

  end process align;

  wr_en   <= valid_d(1);
  wr_addr <= addr_d(1);

end architecture rtl;
