-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- cmult: a complex multiplier, the heart of every digital mixer. RFSoC University, F3 module 4.
--
--   p = (ar + j ai) (br + j bi), all numbers Q1.15
--   pr = ar br - ai bi     pi = ar bi + ai br
--   Each part is rounded to 16 bits, ties going up, and clipped to -32768 or 32767.
--   Results follow their inputs by three clocks.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity cmult is
  port (
    clk       : in    std_logic;
    rst       : in    std_logic; -- synchronous, active high: empties the pipeline
    in_valid  : in    std_logic;
    ar        : in    signed(15 downto 0);
    ai        : in    signed(15 downto 0);
    br        : in    signed(15 downto 0);
    bi        : in    signed(15 downto 0);
    out_valid : out   std_logic;
    pr        : out   signed(15 downto 0);
    pi        : out   signed(15 downto 0)
  );
end entity cmult;

architecture rtl of cmult is

  -- The four products, exact.
  signal rr : signed(31 downto 0);
  signal ii : signed(31 downto 0);
  signal ri : signed(31 downto 0);
  signal ir : signed(31 downto 0);

  -- One bit more, because two products are added.
  signal sum_r : signed(32 downto 0);
  signal sum_i : signed(32 downto 0);
  signal valid : std_logic_vector(1 downto 0);

  function round_and_clip (
    sum : signed(32 downto 0)
  ) return signed is

    variable v : signed(33 downto 0);

  begin

    v := resize(sum, 34) + 16384;              -- plus half an output step

    if v > 1073741823 then                     -- 32768 x 32768 - 1
      return to_signed(32767, 16);
    elsif v < -1073741824 then
      return to_signed(-32768, 16);
    else
      return v(30 downto 15);
    end if;

  end function round_and_clip;

begin

  process (clk)
  begin

    if rising_edge(clk) then
      rr    <= ar * br;
      ii    <= ai * bi;
      ri    <= ar * bi;
      ir    <= ai * br;
      sum_r <= resize(rr, 33) - resize(ii, 33);
      sum_i <= resize(ri, 33) + resize(ir, 33);
      pr    <= round_and_clip(sum_r);
      pi    <= round_and_clip(sum_i);
      if rst = '1' then
        valid     <= "00";
        out_valid <= '0';
      else
        valid     <= valid(0) & in_valid;
        out_valid <= valid(1);
      end if;
    end if;

  end process;

end architecture rtl;
