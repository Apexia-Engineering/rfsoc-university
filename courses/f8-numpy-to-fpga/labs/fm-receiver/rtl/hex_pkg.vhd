-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- hex_pkg: read a table of 16-bit words, one per line, into a ROM. This is what
-- $readmemh does in SystemVerilog.
-- RFSoC University, F8 module 9.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

package hex_pkg is

  type word_array_t is array(natural range <>) of signed(15 downto 0);

  impure function read_hex (
    file_name : string;
    depth     : positive
  ) return word_array_t;

end package hex_pkg;

package body hex_pkg is

  impure function read_hex (
    file_name : string;
    depth     : positive
  ) return word_array_t is

    file     f     : text open read_mode is file_name;
    variable l     : line;
    variable word  : std_logic_vector(15 downto 0);
    variable table : word_array_t(0 to depth - 1);

  begin

    for i in 0 to depth - 1 loop

      readline(f, l);
      hread(l, word);
      table(i) := signed(word);

    end loop;

    return table;

  end function read_hex;

end package body hex_pkg;
