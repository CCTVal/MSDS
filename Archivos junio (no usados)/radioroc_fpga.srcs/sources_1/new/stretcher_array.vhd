library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity stretcher_array is
    generic (
        N_CH : integer := 64;
        STRETCH_CYCLES : integer := 10 -- 10 ciclos * 10ns = 100ns
    );
    port (
        clk      : in  std_logic;
        rst_n    : in  std_logic;
        trig_in  : in  std_logic_vector(N_CH-1 downto 0);
        trig_out : out std_logic_vector(N_CH-1 downto 0)
    );
end entity;

architecture rtl of stretcher_array is
    type cnt_array is array (0 to N_CH-1) of integer range 0 to STRETCH_CYCLES;
    signal counters : cnt_array := (others => 0);
    signal outputs  : std_logic_vector(N_CH-1 downto 0) := (others => '0');
begin
    trig_out <= outputs;

    process(clk)
    begin
        if rising_edge(clk) then
            if rst_n = '0' then
                counters <= (others => 0);
                outputs  <= (others => '0');
            else
                for i in 0 to N_CH-1 loop
                    if trig_in(i) = '1' then
                        outputs(i)  <= '1';
                        counters(i) <= STRETCH_CYCLES;
                    elsif counters(i) > 0 then
                        counters(i) <= counters(i) - 1;
                        outputs(i)  <= '1';
                    else
                        outputs(i)  <= '0';
                    end if;
                end loop;
            end if;
        end if;
    end process;
end architecture;