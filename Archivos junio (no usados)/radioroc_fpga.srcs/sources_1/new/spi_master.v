library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity spi_master is
  generic (
    DATA_BITS : integer := 1144;  -- Radioroc shift register
    CLK_DIV   : integer := 10     -- 100MHz/10 = 10 MHz SPI SCK
  );
  port (
    clk      : in  std_logic;
    rst_n    : in  std_logic;
    -- Control
    start    : in  std_logic;
    done     : out std_logic;
    data_in  : in  std_logic_vector(DATA_BITS-1 downto 0);
    data_out : out std_logic_vector(DATA_BITS-1 downto 0);
    -- SPI Pins
    sck      : out std_logic;
    csb      : out std_logic;
    mosi     : out std_logic;
    miso     : in  std_logic
  );
end entity;

architecture rtl of spi_master is

  type state_t is (IDLE, CS_SETUP, TRANSFER, CS_HOLD, DONE_ST);
  signal state     : state_t := IDLE;

  signal clk_cnt   : integer range 0 to CLK_DIV-1 := 0;
  signal bit_cnt   : integer range 0 to DATA_BITS  := 0;
  signal sck_int   : std_logic := '0';
  signal csb_int   : std_logic := '1';
  signal sr_tx     : std_logic_vector(DATA_BITS-1 downto 0);
  signal sr_rx     : std_logic_vector(DATA_BITS-1 downto 0);
  signal sck_re    : std_logic;  -- rising edge SCK
  signal sck_fe    : std_logic;  -- falling edge SCK
  signal sck_prev  : std_logic := '0';

begin

  sck  <= sck_int;
  csb  <= csb_int;
  mosi <= sr_tx(DATA_BITS-1);  -- MSB first
  sck_re <= sck_int and (not sck_prev);
  sck_fe <= (not sck_int) and sck_prev;

  p_spi : process(clk)
  begin
    if rising_edge(clk) then
      sck_prev <= sck_int;
      done     <= '0';

      if rst_n = '0' then
        state   <= IDLE;
        sck_int <= '0';
        csb_int <= '1';
        clk_cnt <= 0;
        bit_cnt <= 0;

      else
        case state is

          when IDLE =>
            sck_int <= '0';
            csb_int <= '1';
            if start = '1' then
              sr_tx   <= data_in;
              bit_cnt <= 0;
              clk_cnt <= 0;
              state   <= CS_SETUP;
            end if;

          when CS_SETUP =>  -- CSb baja antes del primer SCK
            csb_int <= '0';
            if clk_cnt = CLK_DIV-1 then
              clk_cnt <= 0;
              state   <= TRANSFER;
            else
              clk_cnt <= clk_cnt + 1;
            end if;

          when TRANSFER =>
            if clk_cnt = CLK_DIV/2-1 then
              sck_int <= not sck_int;
              clk_cnt <= 0;
            else
              clk_cnt <= clk_cnt + 1;
            end if;

            -- Muestrear MISO en flanco de subida
            if sck_re = '1' then
              sr_rx <= sr_rx(DATA_BITS-2 downto 0) & miso;
            end if;

            -- Desplazar MOSI en flanco de bajada
            if sck_fe = '1' then
              sr_tx   <= sr_tx(DATA_BITS-2 downto 0) & '0';
              bit_cnt <= bit_cnt + 1;
              if bit_cnt = DATA_BITS-1 then
                state <= CS_HOLD;
              end if;
            end if;

          when CS_HOLD =>
            sck_int <= '0';
            if clk_cnt = CLK_DIV-1 then
              csb_int  <= '1';
              data_out <= sr_rx;
              clk_cnt  <= 0;
              state    <= DONE_ST;
            else
              clk_cnt <= clk_cnt + 1;
            end if;

          when DONE_ST =>
            done  <= '1';
            state <= IDLE;

        end case;
      end if;
    end if;
  end process;

end architecture;