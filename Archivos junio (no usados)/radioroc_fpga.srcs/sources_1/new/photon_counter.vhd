library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity photon_counter is
  generic (
    N_CH      : integer := 64;
    CNT_WIDTH : integer := 32
  );
  port (
    clk                : in  std_logic;
    rst_n              : in  std_logic;
    clear              : in  std_logic;
    intg_time          : in  std_logic_vector(CNT_WIDTH-1 downto 0);
    intg_run           : out std_logic;
    triggers           : in  std_logic_vector(N_CH-1 downto 0);
    coincidence_event  : out std_logic; 
    coincidence_count  : out std_logic_vector(CNT_WIDTH-1 downto 0);
    coinc_mask         : out std_logic_vector(N_CH-1 downto 0)
  );
end entity photon_counter;

architecture rtl of photon_counter is

  type cnt_matrix is array (0 to N_CH-1) of unsigned(CNT_WIDTH-1 downto 0);
  
  signal cnt_reg          : cnt_matrix := (others => (others => '0'));
  signal cnt_latch        : cnt_matrix := (others => (others => '0'));
  
  signal coinc_reg        : unsigned(CNT_WIDTH-1 downto 0) := (others => '0');
  signal coinc_latch      : unsigned(CNT_WIDTH-1 downto 0) := (others => '0');
  
  signal coinc_mask_reg   : std_logic_vector(N_CH-1 downto 0) := (others => '0');
  signal coinc_mask_latch : std_logic_vector(N_CH-1 downto 0) := (others => '0');
  
  signal intg_cnt         : unsigned(CNT_WIDTH-1 downto 0) := (others => '0');
  signal intg_run_i       : std_logic := '0';
  signal done_r           : std_logic := '0';
  
  signal trig_prev        : std_logic_vector(N_CH-1 downto 0) := (others => '0');
  signal trig_rise        : std_logic_vector(N_CH-1 downto 0) := (others => '0');

  -- Aquí están las señales espejo que solucionan el error de lectura
  signal coinc_event_i    : std_logic := '0';
  signal coinc_event_prev : std_logic := '0';

begin

  trig_rise <= triggers and (not trig_prev);
  intg_run  <= intg_run_i;

  p_count : process(clk)
    variable current_hits : integer range 0 to N_CH;
  begin
    if rising_edge(clk) then
      trig_prev <= triggers;
      done_r    <= '0';
      
      -- 1. Guardamos el estado del ciclo anterior de forma directa
      coinc_event_prev <= coinc_event_i;
 
      if rst_n = '0' or clear = '1' then
        cnt_reg          <= (others => (others => '0'));
        coinc_reg        <= (others => '0');
        coinc_mask_reg   <= (others => '0');
        intg_cnt         <= (others => '0');
        intg_run_i       <= '1';
        coinc_event_prev <= '0';
        coinc_event_i    <= '0';
 
      elsif intg_run_i = '1' then
        current_hits := 0; 
 
        -- Evaluar canales activos
        for ch in 0 to N_CH-1 loop
          if triggers(ch) = '1' then
            current_hits := current_hits + 1;
          end if;
          
          if trig_rise(ch) = '1' then
            if cnt_reg(ch) /= (CNT_WIDTH-1 downto 0 => '1') then
              cnt_reg(ch) <= cnt_reg(ch) + 1;
            end if;
          end if;
        end loop;

        -- 2. Control de la señal de coincidencia actual (Nivel puro)
        if current_hits >= 2 then
          coinc_event_i <= '1';
          coinc_mask_reg <= coinc_mask_reg or triggers;
        else
          coinc_event_i <= '0';
        end if;

        -- 3. DETECTOR DE FLANCO DE SUBIDA ULTRA ESTRICTO:
        -- Solo sumamos si AHORA hay coincidencia Y ANTES NO HABÍA (0 -> 1)
        if (coinc_event_i = '1') and (coinc_event_prev = '0') then
          if coinc_reg /= (CNT_WIDTH-1 downto 0 => '1') then
            coinc_reg <= coinc_reg + 1;
          end if;
        end if;
 
        -- Timer de integración
        intg_cnt <= intg_cnt + 1;
        if intg_cnt >= unsigned(intg_time) - 1 then
          intg_cnt         <= (others => '0');
          intg_run_i       <= '0';
          done_r           <= '1';
          cnt_latch        <= cnt_reg;
          coinc_latch      <= coinc_reg;
          coinc_mask_latch <= coinc_mask_reg;
        end if;
 
      end if;
    end if;
  end process p_count;

  -- Asignaciones finales hacia los puertos externos de salida (out)
  coincidence_event <= coinc_event_i; 
  coinc_mask        <= coinc_mask_latch;
  coincidence_count <= std_logic_vector(coinc_reg); 

end architecture rtl;