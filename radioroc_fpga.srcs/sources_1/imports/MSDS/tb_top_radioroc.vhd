library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.math_real.all;

entity tb_top_radioroc is
-- Un testbench no tiene puertos
end tb_top_radioroc;

architecture behavior of tb_top_radioroc is

    component top_radioroc
    port(
         clk_100mhz   : in  std_logic;
         btn_reset    : in  std_logic;
         roc_sck      : out std_logic;
         roc_csb      : out std_logic;
         roc_mosi     : out std_logic;
         roc_miso     : in  std_logic;
         roc_reset_b  : out std_logic;
         roc_pwr_on   : out std_logic;
         roc_hold     : out std_logic;
         trig_p       : in  std_logic_vector(63 downto 0);
         trig_n       : in  std_logic_vector(63 downto 0);
         uart_tx      : out std_logic;
         uart_rx      : in  std_logic;
         coincidence_event : out std_logic;
         led          : out std_logic_vector(3 downto 0)
        );
    end component;

    -- Señales de entrada
    signal clk_100mhz  : std_logic := '0';
    signal btn_reset   : std_logic := '0';
    signal roc_miso    : std_logic := '0';
    signal trig_p      : std_logic_vector(63 downto 0) := (others => '0');
    signal trig_n      : std_logic_vector(63 downto 0) := (others => '1');
    signal uart_rx     : std_logic := '1';

    -- Señales de salida
    signal roc_sck     : std_logic;
    signal roc_csb     : std_logic;
    signal roc_mosi    : std_logic;
    signal roc_reset_b : std_logic;
    signal roc_pwr_on  : std_logic;
    signal roc_hold    : std_logic;
    signal uart_tx     : std_logic;
    signal coincidence_event : std_logic;
    signal led         : std_logic_vector(3 downto 0);

    signal sim_done    : boolean := false;

    constant clk_period : time := 10 ns; 
    constant bit_time   : time := 8680 ns; -- 115200 baud

    procedure send_uart_byte(
        constant data : in std_logic_vector(7 downto 0);
        signal tx_line : out std_logic) is
    begin
        tx_line <= '0';
        wait for bit_time;
        for i in 0 to 7 loop
            tx_line <= data(i);
            wait for bit_time;
        end loop;
        tx_line <= '1';
        wait for bit_time;
    end procedure;

begin

    uut: top_radioroc port map (
        clk_100mhz => clk_100mhz,
        btn_reset => btn_reset,
        roc_sck => roc_sck,
        roc_csb => roc_csb,
        roc_mosi => roc_mosi,
        roc_miso => roc_miso,
        roc_reset_b => roc_reset_b,
        roc_pwr_on => roc_pwr_on,
        roc_hold => roc_hold,
        trig_p => trig_p,
        trig_n => trig_n,
        uart_tx => uart_tx,
        uart_rx => uart_rx,
        coincidence_event => coincidence_event,
        led => led
    );

    clk_process :process
    begin
        while not sim_done loop
            clk_100mhz <= '0';
            wait for clk_period/2;
            clk_100mhz <= '1';
            wait for clk_period/2;
        end loop;
        wait;
    end process;

    -- =========================================================================
    -- PROCESO 1: Control secuencial puro (Sin tocar los pines de trigger)
    -- =========================================================================
    ctrl_proc: process
    begin
        btn_reset <= '1';
        wait for 100 ns;
        btn_reset <= '0';
        
        wait for 50 us;

        while now < 5 sec loop
            send_uart_byte(x"01", uart_rx);
            wait for 15 ms;
        end loop;
        wait;
    end process;

    -- =========================================================================
    -- PROCESO 2: Único dueño de los triggers (Inyección controlada + Aleatorio)
    -- =========================================================================
    random_trigger_proc: process
        variable seed1 : positive := 1234;
        variable seed2 : positive := 5678;
        
        variable rand_val    : real;
        variable num_hits    : integer;
        variable hit_chan    : integer;
        variable pulse_width : time;
        variable wait_time   : time;
        variable current_p   : std_logic_vector(63 downto 0);
    begin

        trig_p <= (others => '0');
        trig_n <= (others => '1');
        wait for 1 us;

        -- ─────────────────────────────────────────────────────────────────────
        -- ⚡ INYECCIÓN MANUAL CONTROLADA (Un solo escritor en el bus)
        -- ─────────────────────────────────────────────────────────────────────
        report "--- INICIANDO INYECCION CONTROLADA: DESFASE DE 40 ns ---" severity note;

        trig_p(0) <= '1'; trig_n(0) <= '0';
        wait for 10 ns;
        trig_p(0) <= '0'; trig_n(0) <= '1';
        wait for 40 ns;

        -- Pulso corto en Canal 1 (Dura 10 ns)
        trig_p(1) <= '1'; trig_n(1) <= '0';
        wait for 10 ns;
        trig_p(1) <= '0'; trig_n(1) <= '1';

        -- Margen de seguridad para ver la caída de la coincidencia antes del ruido
        wait for 2 us;
        report "--- FIN INYECCION CONTROLADA: DESFASE DE 40 ns ---" severity note;
        -- ─────────────────────────────────────────────────────────────────────

        -- Bucle Estocástico Tradicional de Rodrigo
        while now < 5 ms loop
            uniform(seed1, seed2, rand_val);
            wait_time := integer(rand_val * 2000.0 + 500.0) * 1 ns;
            wait for wait_time;

            uniform(seed1, seed2, rand_val);
            if rand_val < 0.7 then
                num_hits := 1;
            else
                uniform(seed1, seed2, rand_val);
                num_hits := integer(rand_val * 2.0) + 2;
            end if;

            current_p := (others => '0');

            for i in 1 to num_hits loop
                uniform(seed1, seed2, rand_val);
                hit_chan := integer(rand_val * 63.0);
                current_p(hit_chan) := '1';
            end loop;

            uniform(seed1, seed2, rand_val);
            pulse_width := integer(rand_val * 43.0 + 5.0) * 1 ns;

            trig_p <= current_p;
            trig_n <= not current_p;

            wait for pulse_width;

            trig_p <= (others => '0');
            trig_n <= (others => '1');
        end loop;

        sim_done <= true;
        report "====== SIMULACION COMPLETADA EXITOSAMENTE ======" severity note;
        wait;
    end process;

end architecture;