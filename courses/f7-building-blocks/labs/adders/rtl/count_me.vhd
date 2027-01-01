-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Four small registered designs to count by hand before the tool does. RFSoC University, F7 module 2.
-- Inputs come straight from ports, so every flip-flop in the count is an output register.

-- y = a + b, WIDTH bits

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity add_reg is
  generic (
    WIDTH : positive := 32
  );
  port (
    clk : in    std_logic;
    a   : in    std_logic_vector(WIDTH - 1 downto 0);
    b   : in    std_logic_vector(WIDTH - 1 downto 0);
    y   : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity add_reg;

architecture rtl of add_reg is

begin

  process (clk)
  begin

    if rising_edge(clk) then
      y <= std_logic_vector(unsigned(a) + unsigned(b));
    end if;

  end process;

end architecture rtl;

-- y = one of sixteen WIDTH-bit inputs

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity mux16_reg is
  generic (
    WIDTH : positive := 8
  );
  port (
    clk : in    std_logic;
    d   : in    std_logic_vector(16 * WIDTH - 1 downto 0);
    sel : in    std_logic_vector(3 downto 0);
    y   : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity mux16_reg;

architecture rtl of mux16_reg is

  type word_array_t is array(0 to 15) of std_logic_vector(WIDTH - 1 downto 0);

  signal word : word_array_t;

begin

  split : for i in 0 to 15 generate
    word(i) <= d((i + 1) * WIDTH - 1 downto i * WIDTH);
  end generate split;

  process (clk)
  begin

    if rising_edge(clk) then
      y <= word(to_integer(unsigned(sel)));
    end if;

  end process;

end architecture rtl;

-- eq = (a = b)

library ieee;
use ieee.std_logic_1164.all;

entity equal_reg is
  generic (
    WIDTH : positive := 32
  );
  port (
    clk : in    std_logic;
    a   : in    std_logic_vector(WIDTH - 1 downto 0);
    b   : in    std_logic_vector(WIDTH - 1 downto 0);
    eq  : out   std_logic
  );
end entity equal_reg;

architecture rtl of equal_reg is

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if a = b then
        eq <= '1';
      else
        eq <= '0';
      end if;
    end if;

  end process;

end architecture rtl;

-- a free-running counter with a synchronous reset

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity count_reg is
  generic (
    WIDTH : positive := 32
  );
  port (
    clk : in    std_logic;
    rst : in    std_logic;
    q   : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity count_reg;

architecture rtl of count_reg is

  signal count : unsigned(WIDTH - 1 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        count <= (others => '0');
      else
        count <= count + 1;
      end if;
    end if;

  end process;

  q <= std_logic_vector(count);

end architecture rtl;
