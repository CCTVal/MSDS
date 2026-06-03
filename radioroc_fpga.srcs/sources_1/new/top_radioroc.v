library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity top_radioroc is
  port (
    -- Clock & Reset
    clk_100mhz   : in  std_logic;
    btn_reset     : in  std_logic;

    -- Radioroc SPI Slow Control
    roc_sck       : out std_logic;
    roc_csb       : out std_logic;
    roc_mosi      : out std_logic;
    roc_miso      : in  std_logic;
    roc_reset_b   : out std_logic;
    roc_pwr_on    : out std_logic;
    roc_hold      : out std_logic;

    -- Radioroc 64x LVDS Trigger Inputs
    trig_p        : in  std_logic_vector(63 downto 0);
    trig_n        : in  std_logic_vector(63 downto 0);

    -- UART hacia PC
    uart_tx       : out std_logic;
    uart_rx       : in  std_logic;

    -- LEDs de estado
    led           : out std_logic_vector(3 downto 0)
  );
end entity;

architecture rtl of top_radioroc is

  -- Constantes
  constant SPI_REG_BITS : integer := 1144;  -- Registro Radioroc
  constant N_CH         : integer := 64;

  -- Clocks
  signal clk_sys  : std_logic;  -- 100 MHz sistema
  signal clk_fast : std_logic;  -- 200 MHz sampleo
  signal pll_lock : std_logic;

  -- Reset sincronizado
  signal rst_n    : std_logic;

  -- LVDS → single-ended
  signal trig_se  : std_logic_vector(N_CH-1 downto 0);

  -- SPI control
  signal spi_start     : std_logic;
  signal spi_done      : std_logic;
  signal spi_data_in   : std_logic_vector(SPI_REG_BITS-1 downto 0);

  -- Contadores fotones (64 x 32 bits)
  type cnt_array is array(0 to N_CH-1) of unsigned(31 downto 0);
  signal photon_cnt    : cnt_array;
  signal cnt_latch     : cnt_array;
  signal cnt_clear     : std_logic;
  signal cnt_latch_en  : std_logic;
  signal intg_done     : std_logic;

  -- UART
  signal uart_tx_data  : std_logic_vector(7 downto 0);
  signal uart_tx_valid : std_logic;
  signal uart_tx_ready : std_logic;

  -- Config registro SPI (configuración por defecto Radioroc)
  -- Ver datasheet Weeroc para mapeo de bits exacto
  signal roc_config : std_logic_vector(SPI_REG_BITS-1 downto 0) :=
    (others => '0');  -- Rellenar con config real

begin

  -- ─── PLL / Clock ───────────────────────────────────────────
  u_pll : entity work.clk_wiz_0
    port map(
      clk_in1  => clk_100mhz,
      clk_out1 => clk_sys,
      clk_out2 => clk_fast,
      locked   => pll_lock
    );

  rst_n <= pll_lock and (not btn_reset);

  -- ─── LVDS Buffers (uno por canal) ──────────────────────────
  gen_lvds: for i in 0 to N_CH-1 generate
    u_ibuf : entity work.IBUFDS
      generic map(DIFF_TERM => TRUE, IOSTANDARD => "LVDS_25")
      port map(I => trig_p(i), IB => trig_n(i), O => trig_se(i));
  end generate;

  -- ─── SPI Master ────────────────────────────────────────────
  u_spi : entity work.spi_master
    generic map(DATA_BITS => SPI_REG_BITS, CLK_DIV => 10)
    port map(
      clk      => clk_sys,  rst_n => rst_n,
      start    => spi_start, done  => spi_done,
      data_in  => roc_config,
      sck      => roc_sck,  csb   => roc_csb,
      mosi     => roc_mosi, miso  => roc_miso
    );

  -- ─── Contadores fotones ─────────────────────────────────────
  u_cnt : entity work.photon_counter
    generic map(N_CH => N_CH)
    port map(
      clk       => clk_fast,  rst_n    => rst_n,
      triggers  => trig_se,
      clear     => cnt_clear, latch_en => cnt_latch_en,
      counts    => photon_cnt, intg_done => intg_done
    );

  -- ─── Control state machine ──────────────────────────────────
  u_ctrl : entity work.ctrl_fsm
    port map(
      clk       => clk_sys,   rst_n    => rst_n,
      uart_rx   => uart_rx,
      spi_start => spi_start, spi_done => spi_done,
      intg_done => intg_done,
      cnt_clear => cnt_clear, cnt_latch => cnt_latch_en,
      uart_data => uart_tx_data,
      uart_valid=> uart_tx_valid, uart_ready => uart_tx_ready,
      counts    => photon_cnt
    );

  -- ─── UART TX ────────────────────────────────────────────────
  u_uart : entity work.uart_tx
    generic map(CLK_HZ => 100_000_000, BAUD => 115200)
    port map(
      clk => clk_sys,  rst_n => rst_n,
      data => uart_tx_data,  valid => uart_tx_valid,
      ready => uart_tx_ready, tx => uart_tx
    );

  -- ─── Status ─────────────────────────────────────────────────
  roc_pwr_on  <= rst_n;
  roc_reset_b <= rst_n;
  roc_hold    <= '0';
  led(0) <= pll_lock;
  led(1) <= spi_done;
  led(2) <= intg_done;
  led(3) <= rst_n;

end architecture;