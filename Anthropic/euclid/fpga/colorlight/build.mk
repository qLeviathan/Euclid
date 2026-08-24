# euclid — Colorlight 5A-75B self-test bitstream (open toolchain).
#
#   make            synthesize, place, route, pack
#   make sim        run the same vectors under iverilog first
#   make flash      write to SRAM over JTAG (openFPGALoader)
#   make LANES=55   capacity study instead of the self-test
DEVICE  ?= 25k
PACKAGE ?= CABGA256
SPEED   ?= 6
TOP     ?= selftest_top
DIV     ?= 217
BUILD   ?= build

RTL = ../../rtl/canonicalizer.sv uart_tx.sv selftest_top.sv

all: $(BUILD)/$(TOP).bit

$(BUILD)/$(TOP).json: $(RTL)
	@mkdir -p $(BUILD)
	yosys -p "read_verilog -sv $(RTL); \
	          chparam -set DIV $(DIV) $(TOP); \
	          hierarchy -top $(TOP); \
	          synth_ecp5 -json $@" | tee $(BUILD)/synth.log

$(BUILD)/$(TOP).config: $(BUILD)/$(TOP).json colorlight_5a75b_v7.lpf
	nextpnr-ecp5 --$(DEVICE) --package $(PACKAGE) --speed $(SPEED) \
	  --json $< --lpf colorlight_5a75b_v7.lpf --textcfg $@ \
	  --freq 25 2>&1 | tee $(BUILD)/pnr.log

$(BUILD)/$(TOP).bit: $(BUILD)/$(TOP).config
	ecppack --compress $< $@

sim:
	iverilog -g2012 -o $(BUILD)/sim.vvp ../../rtl/canonicalizer.sv uart_tx.sv \
	  selftest_top.sv tb_selftest.sv -s tb_selftest && vvp $(BUILD)/sim.vvp

flash: $(BUILD)/$(TOP).bit
	openFPGALoader -c ft232 -m $<

clean:
	rm -rf $(BUILD)
.PHONY: all sim flash clean
