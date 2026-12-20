// UPduino v3.1. The FT232H shares pins with SPI. Keep flash deselected.
`timescale 1ns/1ps
module euclid_up5k(input wire uart_rx, output wire uart_tx, output wire spi_ss);
    wire clk;
    // 48 MHz / 8 nominal, divided by 52 for the same 115200 baud link.
    SB_HFOSC #(.CLKHF_DIV("0b11")) osc(
        .CLKHFPU(1'b1), .CLKHFEN(1'b1), .CLKHF(clk));
    assign spi_ss = 1'b1;
    euclid_i9 #(.DIV(52)) core(.clk(clk), .uart_rx(uart_rx), .uart_tx_pin(uart_tx));
endmodule
