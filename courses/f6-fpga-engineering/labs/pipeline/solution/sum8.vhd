-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- sum8: add eight signed samples every clock. RFSoC University, F6 module 4.
-- Reference answer: a tree of adders with a register after every layer.
--
-- LATENCY says how many clocks pass from in_valid to out_valid. Keep it true.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity sum8 is
  generic (
    LATENCY : positive := 4
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;                      -- synchronous, resets the valid bits only
    in_valid  : in    std_logic;
    x         : in    std_logic_vector(127 downto 0); -- eight signed 16-bit samples, x0 in the low bits
    out_valid : out   std_logic;
    sum       : out   std_logic_vector(18 downto 0)   -- signed
  );
end entity sum8;

architecture rtl of sum8 is

  type sample_array is array(0 to 7) of signed(15 downto 0);

  type pair_array is array(0 to 3) of signed(16 downto 0);

  type quad_array is array(0 to 1) of signed(17 downto 0);

  signal a        : sample_array;
  signal b        : pair_array;
  signal c        : quad_array;
  signal valid_sr : std_logic_vector(LATENCY - 1 downto 0);

begin

  -- Stage 1: register the inputs.
  inputs : process (clk)
  begin

    if rising_edge(clk) then

      for i in a'range loop

        a(i) <= signed(x(16 * i + 15 downto 16 * i));

      end loop;

    end if;

  end process inputs;

  -- Each layer adds neighbours and grows by one bit, so nothing can overflow.
  tree : process (clk)
  begin

    if rising_edge(clk) then

      for i in b'range loop

        b(i) <= resize(a(2 * i), 17) + a(2 * i + 1);    -- stage 2: four sums

      end loop;

      for i in c'range loop

        c(i) <= resize(b(2 * i), 18) + b(2 * i + 1);    -- stage 3: two sums

      end loop;

      sum <= std_logic_vector(resize(c(0), 19) + c(1)); -- stage 4: the result
    end if;

  end process tree;

  -- The valid bit takes the same number of steps as the data.
  valid : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        valid_sr <= (others => '0');
      else
        valid_sr <= valid_sr(LATENCY - 2 downto 0) & in_valid;
      end if;
    end if;

  end process valid;

  out_valid <= valid_sr(LATENCY - 1);

end architecture rtl;
