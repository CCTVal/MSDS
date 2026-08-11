library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity top_radioroc is
  port (
    clk_100mhz        : in  std_logic;
    btn_reset         : in  std_logic;
    roc_sck           : out std_logic;
    roc_csb           : out std_logic;
    roc_mosi          : out std_logic;
    roc_miso          : in  std_logic;
    roc_reset_b       : out std_logic;
    roc_pwr_on        : out std_logic;
    roc_hold          : out std_logic;
    trig_p            : in  std_logic_vector(63 downto 0);
    trig_n            : in  std_logic_vector(63 downto 0);
    uart_tx           : out std_logic;
    uart_rx           : in  std_logic;
    coincidence_event : out std_logic; -- SE AGREGÓ EL PUERTO AL TOP PARA LA SIMULACIÓN
    led               : out std_logic_vector(3 downto 0)
  );
end entity;

architecture rtl of top_radioroc is

  constant SPI_REG_BITS : integer := 1144;
  constant N_CH         : integer := 64;
  constant CNT_WIDTH    : integer := 32;

  -- ── Clocks ─────────────────────────────────────────────────
  signal clk_sys  : std_logic;
  signal clk_fast : std_logic;
  signal pll_lock : std_logic;
  signal rst_n    : std_logic;

  -- ── Triggers ───────────────────────────────────────────────
  signal trig_se            : std_logic_vector(N_CH-1 downto 0);
  signal triggers_stretched : std_logic_vector(63 downto 0);

  -- ── Coincidencias Internas ─────────────────────────────────
  signal coincidence_event_i : std_logic := '0'; -- SEÑAL ESPEJO CRUCIAL

  -- ── SPI ────────────────────────────────────────────────────
  signal spi_start    : std_logic;
  signal spi_done     : std_logic;
  signal spi_data_out : std_logic_vector(SPI_REG_BITS-1 downto 0);  -- MISO capturado
  signal roc_config   : std_logic_vector(SPI_REG_BITS-1 downto 0);  -- viene de ctrl_fsm

  -- ── Photon counter ─────────────────────────────────────────
  signal photon_cnt    : std_logic_vector(N_CH*CNT_WIDTH-1 downto 0);
  signal cnt_clear     : std_logic;
  signal intg_done     : std_logic;
  signal intg_start    : std_logic;   -- ctrl_fsm lo genera; photon_counter no lo usa

  -- intg_time: ctrl_fsm → unsigned; photon_counter → std_logic_vector
  signal intg_time_u   : unsigned(31 downto 0);
  signal intg_time_slv : std_logic_vector(31 downto 0);

  -- ── UART ───────────────────────────────────────────────────
  signal uart_rx_data  : std_logic_vector(7 downto 0);
  signal uart_rx_valid : std_logic;
  signal uart_tx_data  : std_logic_vector(7 downto 0);
  signal uart_tx_valid : std_logic;
  signal uart_tx_ready : std_logic;

begin

  -- ─── STUB PLL (simulación sin clk_wiz_0) ───────────────────
  clk_sys  <= clk_100mhz;   -- 100 MHz
  clk_fast <= clk_100mhz;   -- En real sería 200 MHz via PLL
  pll_lock <= '1';           -- Siempre bloqueado en simulación

  rst_n <= pll_lock and (not btn_reset);

  -- ─── STUB LVDS (simulación sin IBUFDS) ─────────────────────
  trig_se <= trig_p;         -- Ignorar trig_n en simulación

  -- ─── Conversión de tipo intg_time ──────────────────────────
  intg_time_slv <= std_logic_vector(intg_time_u);

  -- ─── SPI Master ─────────────────────────────────────────────
  u_spi : entity work.spi_master
    generic map(
      DATA_BITS => SPI_REG_BITS,
      CLK_DIV   => 10
    )
    port map(
      clk      => clk_sys,
      rst_n    => rst_n,
      start    => spi_start,
      done     => spi_done,
      data_in  => roc_config,
      data_out => spi_data_out,
      sck      => roc_sck,
      csb      => roc_csb,
      mosi     => roc_mosi,
      miso     => roc_miso
    );

  -- ─── Estrechador de pulso ──────────────────────────────────
  u_stretcher : entity work.stretcher_array
    generic map (
      N_CH           => 64,
      STRETCH_CYCLES => 10 -- 100ns si el clock es de 100MHz
    )
    port map(
      clk      => clk_sys,
      rst_n    => rst_n,
      trig_in  => trig_se,
      trig_out => triggers_stretched
    );

  -- ─── Photon Counter ─────────────────────────────────────────
  u_cnt : entity work.photon_counter
    generic map(
      N_CH        => N_CH,
      CNT_WIDTH   => CNT_WIDTH
    )
    port map(
      clk               => clk_fast,
      rst_n             => rst_n,
      clear             => cnt_clear,
      intg_time         => intg_time_slv,   
      intg_run          => open, -- Mapeado al puerto del nuevo archivo
      triggers          => triggers_stretched,
      coincidence_event => coincidence_event_i, -- SE CONECTA LA SEÑAL INTERMEDIA ACÁ
      coincidence_count => open,  
      coinc_mask        => open
    );

  -- ─── UART RX ────────────────────────────────────────────────
  u_uart_rx : entity work.uart_rx
    generic map(
      CLK_HZ => 100_000_000,
      BAUD   => 115200
    )
    port map(
      clk   => clk_sys,
      rst_n => rst_n,
      rx    => uart_rx,
      data  => uart_rx_data,
      valid => uart_rx_valid
    );

  -- ─── Control FSM ────────────────────────────────────────────
  u_ctrl : entity work.ctrl_fsm
    generic map(
      N_CH     => N_CH,
      SPI_BITS => SPI_REG_BITS
    )
    port map(
      clk           => clk_sys,
      rst_n         => rst_n,
      uart_rx_data  => uart_rx_data,
      uart_rx_valid => uart_rx_valid,
      spi_start     => spi_start,
      spi_done      => spi_done,
      roc_config    => roc_config,
      intg_start    => intg_start,
      intg_time     => intg_time_u,
      intg_done     => intg_done,
      cnt_clear     => cnt_clear,
      counts        => photon_cnt,
      uart_tx_data  => uart_tx_data,
      uart_tx_valid => uart_tx_valid,
      uart_tx_ready => uart_tx_ready
    );

  -- ─── UART TX ────────────────────────────────────────────────
  u_uart_tx : entity work.uart_tx
    generic map(
      CLK_HZ => 100_000_000,
      BAUD   => 115200
    )
    port map(
      clk   => clk_sys,
      rst_n => rst_n,
      data  => uart_tx_data,
      valid => uart_tx_valid,
      ready => uart_tx_ready,
      tx    => uart_tx
    );

  -- ─── Asignaciones Concurrentes Físicas ──────────────────────
  coincidence_event <= coincidence_event_i; -- TRASPASO AL PIN EXTERIOR

  roc_pwr_on  <= rst_n;
  roc_reset_b <= rst_n;
  roc_hold    <= '0';
  led(0)      <= pll_lock;
  led(1)      <= spi_done;
  led(2)      <= intg_done;
  led(3)      <= rst_n;

end architecture;