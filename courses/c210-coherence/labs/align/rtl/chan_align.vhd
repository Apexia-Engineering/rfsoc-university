-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Alignment stage for N_CH channels: each one gets a whole-sample shift of 0 to 15 and a 16-tap
-- complex FIR (labs/frac-delay/rtl/cfir).
--
--   load with load_ch, load_addr, load_re, load_im   one tap of one channel, into its standby bank
--   load_shift with load_ch and shift                the channel's standby shift
--   commit                                           every channel switches to its standby values
--
-- All channels share in_valid, so their samples stay in step. Channel 0 is in the low bits.
-- After a commit that changes a shift, ignore the next 32 output samples: they mix old and new.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity chan_align is
  generic (
    N_CH : positive := 4
  );
  port (
    clk        : in    std_logic;
    rst        : in    std_logic;
    load       : in    std_logic;
    load_shift : in    std_logic;
    load_ch    : in    unsigned(3 downto 0);
    load_addr  : in    unsigned(7 downto 0);
    load_re    : in    signed(17 downto 0);
    load_im    : in    signed(17 downto 0);
    shift      : in    unsigned(3 downto 0);
    commit     : in    std_logic;
    in_valid   : in    std_logic;
    in_re      : in    std_logic_vector(16 * N_CH - 1 downto 0);
    in_im      : in    std_logic_vector(16 * N_CH - 1 downto 0);
    out_valid  : out   std_logic;
    out_re     : out   std_logic_vector(16 * N_CH - 1 downto 0);
    out_im     : out   std_logic_vector(16 * N_CH - 1 downto 0)
  );
end entity chan_align;

architecture rtl of chan_align is

  type line_t is array(0 to 15) of std_logic_vector(31 downto 0);

  signal valids : std_logic_vector(N_CH - 1 downto 0);

begin

  out_valid <= valids(0);

  g_ch : for i in 0 to N_CH - 1 generate

    signal mine    : std_logic;
    signal my_load : std_logic;
    signal standby : unsigned(3 downto 0)          := (others => '0');
    signal active  : unsigned(3 downto 0)          := (others => '0');
    signal history : line_t                        := (others => (others => '0'));
    signal picked  : std_logic_vector(31 downto 0) := (others => '0');
    signal valid   : std_logic                     := '0';
    signal newest  : std_logic_vector(31 downto 0);
    signal fir_re  : signed(15 downto 0);
    signal fir_im  : signed(15 downto 0);

  begin

    mine    <= '1' when load_ch = i else
               '0';
    my_load <= load and mine;
    newest  <= in_im(16 * i + 15 downto 16 * i) & in_re(16 * i + 15 downto 16 * i);

    whole_samples : process (clk)
    begin

      if rising_edge(clk) then
        if load_shift = '1' and mine = '1' then
          standby <= shift;
        end if;
        if commit = '1' then
          active <= standby;
        end if;

        if in_valid = '1' then
          history <= newest & history(0 to 14);
          if active = 0 then
            picked <= newest;
          else
            picked <= history(to_integer(active) - 1);
          end if;
        end if;
        valid <= in_valid;

        if rst = '1' then
          valid   <= '0';
          standby <= (others => '0');
          active  <= (others => '0');
          history <= (others => (others => '0'));
        end if;
      end if;

    end process whole_samples;

    u_fir : entity work.cfir
      port map (
        clk       => clk,
        rst       => rst,
        load      => my_load,
        load_addr => load_addr,
        load_re   => load_re,
        load_im   => load_im,
        commit    => commit,
        in_valid  => valid,
        in_re     => signed(picked(15 downto 0)),
        in_im     => signed(picked(31 downto 16)),
        out_valid => valids(i),
        out_re    => fir_re,
        out_im    => fir_im
      );

    out_re(16 * i + 15 downto 16 * i) <= std_logic_vector(fir_re);
    out_im(16 * i + 15 downto 16 * i) <= std_logic_vector(fir_im);

  end generate g_ch;

end architecture rtl;
