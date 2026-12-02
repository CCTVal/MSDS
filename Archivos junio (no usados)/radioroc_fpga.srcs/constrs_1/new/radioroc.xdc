## ═══════════════════════════════════════════════════
## radioroc.xdc — Artix-7 100T LVDS Photon Counter
## Adaptar PACKAGE_PIN según tu PCB
## ═══════════════════════════════════════════════════

## Clock principal 100 MHz
set_property PACKAGE_PIN E3  [get_ports {clk_100mhz}]
set_property IOSTANDARD LVCMOS33 [get_ports {clk_100mhz}]
create_clock -name sys_clk -period 10.000 [get_ports {clk_100mhz}]

## Reset (botón)
set_property PACKAGE_PIN C2  [get_ports {btn_reset}]
set_property IOSTANDARD LVCMOS33 [get_ports {btn_reset}]

## ─── SPI al Radioroc ─────────────────────────────────
## SCK — reloj SPI
set_property PACKAGE_PIN G1  [get_ports {roc_sck}]
set_property IOSTANDARD LVCMOS33 [get_ports {roc_sck}]
## CSb — chip select activo bajo
set_property PACKAGE_PIN G2  [get_ports {roc_csb}]
set_property IOSTANDARD LVCMOS33 [get_ports {roc_csb}]
## MOSI — datos config hacia el ASIC
set_property PACKAGE_PIN H1  [get_ports {roc_mosi}]
set_property IOSTANDARD LVCMOS33 [get_ports {roc_mosi}]
## MISO — readback del ASIC
set_property PACKAGE_PIN H2  [get_ports {roc_miso}]
set_property IOSTANDARD LVCMOS33 [get_ports {roc_miso}]
## RESET_b, PWR_ON, HOLD
set_property PACKAGE_PIN J1  [get_ports {roc_reset_b}]
set_property IOSTANDARD LVCMOS33 [get_ports {roc_reset_b}]
set_property PACKAGE_PIN J2  [get_ports {roc_pwr_on}]
set_property IOSTANDARD LVCMOS33 [get_ports {roc_pwr_on}]
set_property PACKAGE_PIN K1  [get_ports {roc_hold}]
set_property IOSTANDARD LVCMOS33 [get_ports {roc_hold}]

## ─── LVDS Triggers Radioroc ch[0..15] (banco 34, VCCO=2.5V) ──
## El banco LVDS debe tener VCCO=2.5V en el diseño de PCB
set_property PACKAGE_PIN M2   [get_ports {trig_p[0]}]
set_property PACKAGE_PIN M1   [get_ports {trig_n[0]}]
set_property IOSTANDARD LVDS_25 [get_ports {trig_p[0]}]
set_property IOSTANDARD LVDS_25 [get_ports {trig_n[0]}]
set_property DIFF_TERM TRUE    [get_ports {trig_p[0]}]

set_property PACKAGE_PIN N2   [get_ports {trig_p[1]}]
set_property PACKAGE_PIN N1   [get_ports {trig_n[1]}]
set_property IOSTANDARD LVDS_25 [get_ports {trig_p[1]}]
set_property IOSTANDARD LVDS_25 [get_ports {trig_n[1]}]
set_property DIFF_TERM TRUE    [get_ports {trig_p[1]}]

## ... repetir para ch[2] hasta ch[63]
## (generar con script TCL o completar manualmente)

## Timing: los triggers pueden llegar asíncronos al clk del sistema
## Declarar como false path si se sincronizan con CDC
set_false_path -from [get_ports {trig_p[*]}]
set_false_path -from [get_ports {trig_n[*]}]

## ─── UART ────────────────────────────────────────────
set_property PACKAGE_PIN D4  [get_ports {uart_tx}]
set_property IOSTANDARD LVCMOS33 [get_ports {uart_tx}]
set_property PACKAGE_PIN C4  [get_ports {uart_rx}]
set_property IOSTANDARD LVCMOS33 [get_ports {uart_rx}]

## ─── LEDs ────────────────────────────────────────────
set_property PACKAGE_PIN H17 [get_ports {led[0]}]
set_property PACKAGE_PIN K15 [get_ports {led[1]}]
set_property PACKAGE_PIN J13 [get_ports {led[2]}]
set_property PACKAGE_PIN N14 [get_ports {led[3]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[*]}]

## ─── Configuración global ────────────────────────────
set_property CFGBVS VCCO [current_design]
set_property CONFIG_VOLTAGE 3.3 [current_design]

## Script TCL para generar los 64 constraints LVDS automáticamente:
## (pegar en Vivado TCL console y adaptar los pines reales)
##
## for {set i 0} {$i < 64} {incr i} {
##   set_property PACKAGE_PIN [lindex $pin_list $i] [get_ports trig_p[$i]]
##   set_property IOSTANDARD LVDS_25 [get_ports trig_p[$i]]
##   set_property DIFF_TERM TRUE [get_ports trig_p[$i]]
## }