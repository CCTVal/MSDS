vlib modelsim_lib/work
vlib modelsim_lib/msim

vlib modelsim_lib/msim/xpm
vlib modelsim_lib/msim/xil_defaultlib

vmap xpm modelsim_lib/msim/xpm
vmap xil_defaultlib modelsim_lib/msim/xil_defaultlib

vlog -work xpm  -incr -mfcu  -sv "+incdir+../../../../../../../../AMDDesignTools/2025.2/Vivado/data/rsb/busdef" "+incdir+../../../radioroc_fpga.gen/sources_1/ip/clk_wiz_0" \
"C:/AMDDesignTools/2025.2/Vivado/data/ip/xpm/xpm_cdc/hdl/xpm_cdc.sv" \

vcom -work xpm  -93  \
"C:/AMDDesignTools/2025.2/Vivado/data/ip/xpm/xpm_VCOMP.vhd" \

vlog -work xil_defaultlib  -incr -mfcu  "+incdir+../../../../../../../../AMDDesignTools/2025.2/Vivado/data/rsb/busdef" "+incdir+../../../radioroc_fpga.gen/sources_1/ip/clk_wiz_0" \
"../../../radioroc_fpga.gen/sources_1/ip/clk_wiz_0/clk_wiz_0_clk_wiz.v" \
"../../../radioroc_fpga.gen/sources_1/ip/clk_wiz_0/clk_wiz_0.v" \

vcom -work xil_defaultlib  -93  \
"../../../radioroc_fpga.srcs/sources_1/new/photon_counter.v" \
"../../../radioroc_fpga.srcs/sources_1/new/spi_master.v" \
"../../../radioroc_fpga.srcs/sources_1/new/uart_tx.v" \
"../../../radioroc_fpga.srcs/sources_1/new/top_radioroc.v" \

vlog -work xil_defaultlib \
"glbl.v"

