-- =============================================================================
-- uart_tx.vhd
-- UART Transmisor 8N1 — para proyecto Radioroc / Artix-7 100T
-- =============================================================================
-- Configuración: 8 bits de datos, sin paridad, 1 bit de stop (8N1)
-- Baud rate y frecuencia de reloj configurables por genéricos
-- Interfaz tipo "ready/valid" handshake
--
-- Uso típico:
--   CLK_HZ = 100_000_000 (100 MHz)
--   BAUD   = 115200
--
-- Para el protocolo del proyecto:
--   El ctrl_fsm envía bytes uno por uno usando valid/ready.
--   Cuando ready='1', se puede presentar nuevo dato con valid='1'.
--   El módulo acepta el dato en ese ciclo y lo transmite.
--
-- Paquete de respuesta al PC (64 contadores × 4 bytes = 268 bytes total):
--   [0xAA][0x55][N_CH=64][cnt0_B0..B3][cnt1_B0..B3]...[cnt63_B0..B3][CHK]
-- =============================================================================
 
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
 
-- =============================================================================
entity uart_tx is
-- =============================================================================
  generic (
    CLK_HZ : integer := 100_000_000;  -- Frecuencia del reloj del sistema (Hz)
    BAUD   : integer := 115200         -- Baud rate deseado
  );
  port (
    -- Clock y reset
    clk    : in  std_logic;
    rst_n  : in  std_logic;  -- Reset activo bajo, sincrónico
 
    -- Interfaz de datos (handshake ready/valid)
    data   : in  std_logic_vector(7 downto 0);  -- Byte a transmitir
    valid  : in  std_logic;   -- '1' cuando 'data' es válido y se quiere enviar
    ready  : out std_logic;   -- '1' cuando el módulo puede aceptar un nuevo byte
 
    -- Pin UART
    tx     : out std_logic    -- Línea serie TX (idle = '1')
  );
end entity uart_tx;
 
-- =============================================================================
architecture rtl of uart_tx is
-- =============================================================================
 
  -- Número de ciclos de reloj por bit de UART
  -- Ej: 100_000_000 / 115200 = 868 ciclos/bit
  constant CLKS_PER_BIT : integer := CLK_HZ / BAUD;
 
  -- Máquina de estados
  type state_t is (
    ST_IDLE,   -- Esperando dato
    ST_START,  -- Enviando bit de start (0)
    ST_DATA,   -- Enviando 8 bits de datos (LSB primero)
    ST_STOP    -- Enviando bit de stop (1)
  );
  signal state : state_t := ST_IDLE;
 
  -- Registros internos
  signal clk_cnt  : integer range 0 to CLKS_PER_BIT - 1 := 0;
  signal bit_idx  : integer range 0 to 7 := 0;
  signal shift_r  : std_logic_vector(7 downto 0) := (others => '0');
  signal tx_reg   : std_logic := '1';
  signal ready_r  : std_logic := '1';
 
begin
 
  -- Salidas registradas
  tx    <= tx_reg;
  ready <= ready_r;
 
  -- ==========================================================================
  -- Proceso principal FSM UART
  -- ==========================================================================
  p_uart_tx : process(clk)
  begin
    if rising_edge(clk) then
 
      if rst_n = '0' then
        -- Reset síncrono
        state    <= ST_IDLE;
        tx_reg   <= '1';
        ready_r  <= '1';
        clk_cnt  <= 0;
        bit_idx  <= 0;
        shift_r  <= (others => '0');
 
      else
        case state is
 
          -- ──────────────────────────────────────────────────────────────────
          when ST_IDLE =>
            tx_reg  <= '1';   -- Línea en reposo = '1'
            ready_r <= '1';   -- Listo para recibir dato
 
            if valid = '1' then
              -- Capturar dato y comenzar transmisión
              shift_r <= data;
              ready_r <= '0';
              clk_cnt <= 0;
              state   <= ST_START;
            end if;
 
          -- ──────────────────────────────────────────────────────────────────
          when ST_START =>
            tx_reg <= '0';    -- Bit de start siempre es 0
 
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0;
              bit_idx <= 0;
              state   <= ST_DATA;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
 
          -- ──────────────────────────────────────────────────────────────────
          when ST_DATA =>
            -- UART 8N1: enviar bits LSB primero
            tx_reg <= shift_r(0);
 
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0;
              shift_r <= '0' & shift_r(7 downto 1);  -- Desplazar 1 bit
 
              if bit_idx = 7 then
                -- Todos los bits de datos enviados
                state <= ST_STOP;
              else
                bit_idx <= bit_idx + 1;
              end if;
 
            else
              clk_cnt <= clk_cnt + 1;
            end if;
 
          -- ──────────────────────────────────────────────────────────────────
          when ST_STOP =>
            tx_reg <= '1';    -- Bit de stop siempre es 1
 
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0;
              ready_r <= '1';
              state   <= ST_IDLE;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
 
        end case;
      end if;
    end if;
  end process p_uart_tx;
 
end architecture rtl;
 
 
-- =============================================================================
-- ctrl_fsm.vhd
-- FSM de control principal — gestiona SPI, integración y envío UART
-- =============================================================================
-- Esta FSM:
--   1. Al arrancar: envía la configuración SPI al Radioroc
--   2. Espera comando del PC por UART (0x01 = iniciar integración)
--   3. Inicia ventana de integración en photon_counter
--   4. Al terminar: serializa los 64 contadores y los envía por UART
--   5. Vuelve a esperar
-- =============================================================================
 
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
 
entity ctrl_fsm is
  generic (
    N_CH      : integer := 64;
    SPI_BITS  : integer := 1144
  );
  port (
    clk         : in  std_logic;
    rst_n       : in  std_logic;
 
    -- UART RX (recibe comandos del PC)
    uart_rx_data  : in  std_logic_vector(7 downto 0);
    uart_rx_valid : in  std_logic;
 
    -- Control SPI master
    spi_start   : out std_logic;
    spi_done    : in  std_logic;
    roc_config  : out std_logic_vector(SPI_BITS-1 downto 0);
 
    -- Control photon_counter
    intg_start  : out std_logic;
    intg_time   : out unsigned(31 downto 0);
    intg_done   : in  std_logic;
    cnt_clear   : out std_logic;
 
    -- Contadores (64 x 32 bits, latched)
    counts      : in  std_logic_vector(N_CH*32-1 downto 0);
 
    -- UART TX
    uart_tx_data  : out std_logic_vector(7 downto 0);
    uart_tx_valid : out std_logic;
    uart_tx_ready : in  std_logic
  );
end entity ctrl_fsm;
 
architecture rtl of ctrl_fsm is
 
  type state_t is (
    ST_RESET,        -- Reset inicial
    ST_SPI_CONFIG,   -- Enviando config SPI al Radioroc
    ST_SPI_WAIT,     -- Esperando fin de SPI
    ST_WAIT_CMD,     -- Esperando comando del PC
    ST_INTG_CLEAR,   -- Limpiando contadores
    ST_INTG_RUN,     -- Esperando fin de integración
    ST_SEND_HDR,     -- Enviando header [0xAA, 0x55, 0x40]
    ST_SEND_DATA,    -- Enviando los 64 x 4 bytes de contadores
    ST_SEND_CHK,     -- Enviando checksum
    ST_DONE          -- Listo, volver a esperar
  );
  signal state : state_t := ST_RESET;
 
  -- Byte index para envío serie
  signal byte_idx  : integer range 0 to N_CH*4+3 := 0;
  signal byte_data : std_logic_vector(7 downto 0);
 
  -- Checksum acumulado
  signal chksum    : unsigned(7 downto 0);
 
  -- Tiempo de integración por defecto: 10 ms a 200 MHz
  constant DEFAULT_INTG : unsigned(31 downto 0) := to_unsigned(2_000_000, 32);
 
  -- Config Radioroc por defecto (todos ceros = reset state)
  -- En producción: cargar aquí los bits reales del registro Weeroc
  constant DEFAULT_CFG : std_logic_vector(SPI_BITS-1 downto 0) := (others => '0');
 
  signal intg_time_r  : unsigned(31 downto 0) := DEFAULT_INTG;
  signal reset_cnt    : integer range 0 to 255 := 0;
 
begin
 
  roc_config <= DEFAULT_CFG;
  intg_time  <= intg_time_r;
 
  -- Extrae byte del array de contadores (little-endian)
  -- byte_idx: 0..3 = cnt[0], 4..7 = cnt[1], ...
  process(byte_idx, counts)
    variable ch   : integer;
    variable bpos : integer;
    variable val  : unsigned(31 downto 0);
  begin
    ch   := byte_idx / 4;
    bpos := byte_idx mod 4;
    -- Extraer word de 32 bits del canal ch
    val  := unsigned(counts((ch+1)*32-1 downto ch*32));
    -- Little-endian: byte 0 = LSB
    case bpos is
      when 0 => byte_data <= std_logic_vector(val( 7 downto  0));
      when 1 => byte_data <= std_logic_vector(val(15 downto  8));
      when 2 => byte_data <= std_logic_vector(val(23 downto 16));
      when 3 => byte_data <= std_logic_vector(val(31 downto 24));
      when others => byte_data <= x"00";
    end case;
  end process;
 
  p_fsm : process(clk)
  begin
    if rising_edge(clk) then
      -- Defaults de un pulso
      spi_start     <= '0';
      intg_start    <= '0';
      cnt_clear     <= '0';
      uart_tx_valid <= '0';
 
      if rst_n = '0' then
        state     <= ST_RESET;
        reset_cnt <= 0;
      else
        case state is
 
          when ST_RESET =>
            -- Esperar algunos ciclos antes de arrancar
            if reset_cnt = 255 then
              state <= ST_SPI_CONFIG;
            else
              reset_cnt <= reset_cnt + 1;
            end if;
 
          when ST_SPI_CONFIG =>
            spi_start <= '1';
            state     <= ST_SPI_WAIT;
 
          when ST_SPI_WAIT =>
            if spi_done = '1' then
              state <= ST_WAIT_CMD;
            end if;
 
          when ST_WAIT_CMD =>
            -- Esperar byte de comando del PC
            -- 0x01 = adquirir con tiempo por defecto
            -- 0x02 = adquirir con tiempo en payload (4 bytes, no implementado aquí)
            if uart_rx_valid = '1' then
              if uart_rx_data = x"01" then
                intg_time_r <= DEFAULT_INTG;
                state       <= ST_INTG_CLEAR;
              elsif uart_rx_data = x"04" then  -- Reset ASIC
                state <= ST_SPI_CONFIG;
              end if;
            end if;
 
          when ST_INTG_CLEAR =>
            cnt_clear <= '1';
            state     <= ST_INTG_RUN;
 
          when ST_INTG_RUN =>
            if intg_done = '1' then
              byte_idx <= 0;
              chksum   <= x"40";  -- N_CH=64=0x40 entra en el checksum
              state    <= ST_SEND_HDR;
            end if;
 
          -- Cabecera: [0xAA] [0x55] [0x40 = 64 canales]
          when ST_SEND_HDR =>
            if uart_tx_ready = '1' then
              uart_tx_valid <= '1';
              case byte_idx is
                when 0 => uart_tx_data <= x"AA"; byte_idx <= 1;
                when 1 => uart_tx_data <= x"55"; byte_idx <= 2;
                when 2 => uart_tx_data <= x"40"; byte_idx <= 0;
                          state <= ST_SEND_DATA;
                when others => byte_idx <= 0;
              end case;
            end if;
 
          -- Datos: 64 canales x 4 bytes = 256 bytes
          when ST_SEND_DATA =>
            if uart_tx_ready = '1' then
              uart_tx_valid <= '1';
              uart_tx_data  <= byte_data;
              chksum        <= chksum + unsigned(byte_data);
              if byte_idx = N_CH*4 - 1 then
                byte_idx <= 0;
                state    <= ST_SEND_CHK;
              else
                byte_idx <= byte_idx + 1;
              end if;
            end if;
 
          -- Checksum: suma de todos los bytes del payload
          when ST_SEND_CHK =>
            if uart_tx_ready = '1' then
              uart_tx_valid <= '1';
              uart_tx_data  <= std_logic_vector(chksum and x"FF");
              state         <= ST_DONE;
            end if;
 
          when ST_DONE =>
            state <= ST_WAIT_CMD;
 
        end case;
      end if;
    end if;
  end process p_fsm;
 
end architecture rtl;
 
 
-- =============================================================================
-- uart_rx.vhd
-- UART Receptor 8N1 — recibe comandos del PC
-- =============================================================================
 
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
 
entity uart_rx is
  generic (
    CLK_HZ : integer := 100_000_000;
    BAUD   : integer := 115200
  );
  port (
    clk   : in  std_logic;
    rst_n : in  std_logic;
    rx    : in  std_logic;                       -- Línea serie RX
    data  : out std_logic_vector(7 downto 0);   -- Byte recibido
    valid : out std_logic                         -- Pulso 1 ciclo cuando dato válido
  );
end entity uart_rx;
 
architecture rtl of uart_rx is
 
  constant CLKS_PER_BIT  : integer := CLK_HZ / BAUD;
  constant HALF_BIT      : integer := CLKS_PER_BIT / 2;
 
  type state_t is (ST_IDLE, ST_START, ST_DATA, ST_STOP);
  signal state    : state_t := ST_IDLE;
 
  signal clk_cnt  : integer range 0 to CLKS_PER_BIT - 1 := 0;
  signal bit_idx  : integer range 0 to 7 := 0;
  signal shift_r  : std_logic_vector(7 downto 0);
  signal rx_sync  : std_logic_vector(1 downto 0) := "11";  -- 2FF sincronizador
  signal rx_s     : std_logic;
 
begin
 
  -- Sincronizar RX al dominio del reloj (2 flip-flops)
  process(clk)
  begin
    if rising_edge(clk) then
      rx_sync <= rx_sync(0) & rx;
    end if;
  end process;
  rx_s <= rx_sync(1);
 
  p_rx : process(clk)
  begin
    if rising_edge(clk) then
      valid <= '0';
 
      if rst_n = '0' then
        state   <= ST_IDLE;
        clk_cnt <= 0;
        bit_idx <= 0;
 
      else
        case state is
 
          when ST_IDLE =>
            if rx_s = '0' then    -- Flanco de bajada = bit de start
              clk_cnt <= 0;
              state   <= ST_START;
            end if;
 
          when ST_START =>
            -- Muestrear en el centro del bit de start
            if clk_cnt = HALF_BIT - 1 then
              if rx_s = '0' then  -- Confirmar bit de start válido
                clk_cnt <= 0;
                bit_idx <= 0;
                state   <= ST_DATA;
              else
                state <= ST_IDLE;  -- Falsa alarma (ruido)
              end if;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
 
          when ST_DATA =>
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0;
              -- Capturar bit (LSB primero)
              shift_r <= rx_s & shift_r(7 downto 1);
              if bit_idx = 7 then
                state <= ST_STOP;
              else
                bit_idx <= bit_idx + 1;
              end if;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
 
          when ST_STOP =>
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0;
              if rx_s = '1' then  -- Bit de stop válido
                data  <= shift_r;
                valid <= '1';
              end if;
              state <= ST_IDLE;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
 
        end case;
      end if;
    end if;
  end process p_rx;
 
end architecture rtl;