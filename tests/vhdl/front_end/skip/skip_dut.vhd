library ieee;
use ieee.std_logic_1164.all;

entity skip_dut is
port (
    d : in std_logic;
    q : out std_logic
);
end entity skip_dut;

architecture rtl of skip_dut is
begin
    q <= d;
end architecture rtl;
