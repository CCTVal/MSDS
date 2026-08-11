library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity photon_counter is
  generic (
    N_CH        : integer := 64;
    CNT_WIDTH   : integer := 32;
    -- Ventana integración: 200MHz × 1ms = 200,000 ciclos
    INTG_CYCLES : integer := 200_000
  );
  port (
    clk        : in  std_logic;  -- 200 MHz
    rst_n      : in  std_logic;
    triggers   : in  std_logic_vector(N_CH-1 downto 0);
    clear      : in  std_logic;   -- limpia contadores
    latch_en   : in  std_logic;   -- congela lectura
    intg_time  : in  unsigned(31 downto 0);  -- ciclos de integración
    counts     : out array(0 to N_CH-1) of unsigned(CNT_WIDTH-1 downto 0);
    intg_done  : out std_logic
  );
end entity;

architecture rtl of photon_counter is

  type cnt_arr is array(0 to N_CH-1) of unsigned(CNT_WIDTH-1 downto 0);
  signal cnt_reg   : cnt_arr := (others => (others => '0'));
  signal cnt_latch : cnt_arr;
  signal trig_prev : std_logic_vector(N_CH-1 downto 0) := (others => '0');
  signal trig_rise : std_logic_vector(N_CH-1 downto 0);

  -- Integración timer
  signal intg_cnt  : unsigned(31 downto 0) := (others => '0');
  signal intg_run  : std_logic := '0';
  signal done_int  : std_logic := '0';

begin

  -- Detección de flanco de subida en cada canal
  trig_rise <= triggers and (not trig_prev);

  p_cnt : process(clk)
  begin
    if rising_edge(clk) then
      trig_prev <= triggers;
      done_int  <= '0';

      if rst_n = '0' or clear = '1' then
        cnt_reg  <= (others => (others => '0'));
        intg_cnt <= (others => '0');
        intg_run <= '1';

      elsif intg_run = '1' then
        -- Contar fotones en todos los canales
        for i in 0 to N_CH-1 loop
          if trig_rise(i) = '1' then
            if cnt_reg(i) /= (others => '1') then  -- Saturación
              cnt_reg(i) <= cnt_reg(i) + 1;
            end if;
          end if;
        end loop;

        -- Timer de integración
        intg_cnt <= intg_cnt + 1;
        if intg_cnt >= intg_time - 1 then
          intg_cnt <= (others => '0');
          intg_run <= '0';
          done_int <= '1';
          -- Latching automático al fin de integración
          cnt_latch <= cnt_reg;
        end if;

      elsif latch_en = '1' then
        cnt_latch <= cnt_reg;

      end if;
    end if;
  end process;

  counts    <= cnt_latch;
  intg_done <= done_int;

end architecture;

-- ═══════════════════════════════════════════════════════
-- uart_tx.vhd — UART 8N1 genérico
-- ═══════════════════════════════════════════════════════
entity uart_tx is
  generic(CLK_HZ : integer := 100_000_000; BAUD : integer := 115200);
  port(
    clk   : in  std_logic; rst_n  : in  std_logic;
    data  : in  std_logic_vector(7 downto 0);
    valid : in  std_logic;  ready  : out std_logic;
    tx    : out std_logic
  );
end entity;

architecture rtl of uart_tx is
  constant PERIOD : integer := CLK_HZ / BAUD;
  type state_t is (IDLE, START, DATA, STOP);
  signal state  : state_t := IDLE;
  signal clk_c  : integer range 0 to PERIOD-1 := 0;
  signal bit_c  : integer range 0 to 7 := 0;
  signal sr     : std_logic_vector(7 downto 0);
begin
  ready <= '1' when state = IDLE else '0';
  p_uart: process(clk) begin
    if rising_edge(clk) then
      if rst_n='0' then state<=IDLE; tx<='1';
      else
        case state is
          when IDLE  => tx <= '1';
            if valid='1' then sr<=data; state<=START; clk_c<=0; end if;
          when START => tx <= '0';
            if clk_c=PERIOD-1 then state<=DATA; clk_c<=0; bit_c<=0;
            else clk_c<=clk_c+1; end if;
          when DATA  => tx <= sr(0);
            if clk_c=PERIOD-1 then
              clk_c<=0; sr<='0'&sr(7 downto 1);
              if bit_c=7 then state<=STOP; else bit_c<=bit_c+1; end if;
            else clk_c<=clk_c+1; end if;
          when STOP  => tx <= '1';
            if clk_c=PERIOD-1 then state<=IDLE; clk_c<=0;
            else clk_c<=clk_c+1; end if;
        end case;
      end if;
    end if;
  end process;
end architecture;