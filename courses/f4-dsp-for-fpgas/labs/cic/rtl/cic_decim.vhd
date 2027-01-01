-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- cic_decim: N integrators at the input rate, N combs at the output rate, and no
-- multiplier. RFSoC University, F4 module 4.
--
-- Two jobs:
--   1. Write the comb section. Each comb outputs its input minus the input it had
--      at the previous output sample. Right now the samples pass straight through.
--   2. Choose ACC_W. Each integrator adds up 2**R_LOG2 samples, and there are N of
--      them in a row. This value is enough for one.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity cic_decim is
  generic (
    IN_W   : positive := 16;
    R_LOG2 : positive := 4; -- decimate by 2**R_LOG2
    N      : positive := 4  -- stages
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    x       : in    signed(IN_W - 1 downto 0); -- one sample every clock
    y       : out   signed(IN_W + N * R_LOG2 - 1 downto 0);
    y_valid : out   std_logic                  -- one clock in every 2**R_LOG2
  );
end entity cic_decim;

architecture rtl of cic_decim is

  constant OUT_W : positive := IN_W + N * R_LOG2;
  constant ACC_W : positive := IN_W + R_LOG2; -- your number

  type acc_array is array(natural range <>) of signed(ACC_W - 1 downto 0);

  signal integ : acc_array(0 to N - 1); -- run at the input rate
  signal c     : acc_array(0 to N);     -- c(0) samples the last integrator
  signal z     : acc_array(0 to N - 1); -- what each comb saw last time
  signal count : unsigned(R_LOG2 - 1 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        count   <= (others => '0');
        y_valid <= '0';
        integ   <= (others => (others => '0'));
        c       <= (others => (others => '0'));
        z       <= (others => (others => '0'));
      else
        count   <= count + 1;
        y_valid <= and count;
        -- Integrators: these overflow all the time, and that is fine.
        integ(0) <= integ(0) + resize(x, ACC_W);

        for k in 1 to N - 1 loop

          integ(k) <= integ(k) + integ(k - 1);

        end loop;

        -- Combs: one step for every output sample.
        if (and count) = '1' then
          c(0) <= integ(N - 1);

          for k in 0 to N - 1 loop

            z(k)     <= c(k);
            c(k + 1) <= c(k); -- your comb

          end loop;

        end if;
      end if;
    end if;

  end process;

  y <= resize(c(N), OUT_W);

end architecture rtl;
