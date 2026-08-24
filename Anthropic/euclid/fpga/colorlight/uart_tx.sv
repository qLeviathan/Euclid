// euclid/fpga/colorlight/uart_tx.sv — 8N1 transmitter, exact divisor.
//
// The board's only external clock is a 25 MHz oscillator, so the achievable
// baud set is 25 MHz / DIV. Powers of two divide exactly and carry no
// framing error; a nominal 3,000,000 baud would land on 3,125,000, which is
// 4.17% away and wider than 8N1 tolerates. DIV is therefore a power of two
// by default:
//
//   DIV     baud         bytes/s     shell
//     2     12,500,000   1,250,000   F(30)
//     4      6,250,000     625,000   F(29)
//     8      3,125,000     312,500   F(27)
//    16      1,562,500     156,250   F(26)
//   217        115,207      11,521   F(21)   (nominal 115200, 0.01% error)
`timescale 1ns/1ps
module uart_tx #(parameter integer DIV = 2) (
    input  wire       clk,
    input  wire       rst,
    input  wire       stb,        // pulse to send data
    input  wire [7:0] data,
    output reg        tx,
    output reg        ready
);
    localparam integer CW = (DIV <= 2) ? 1 : $clog2(DIV);
    reg [CW-1:0] cnt;
    reg [3:0]    bitno;
    reg [9:0]    shifter;         // {stop, data, start}

    always @(posedge clk) begin
        if (rst) begin
            tx <= 1'b1; ready <= 1'b1; cnt <= 0; bitno <= 4'd0; shifter <= 10'h3FF;
        end else if (ready) begin
            tx <= 1'b1;
            if (stb) begin
                shifter <= {1'b1, data, 1'b0};
                ready   <= 1'b0;
                bitno   <= 4'd0;
                cnt     <= 0;
            end
        end else begin
            if (cnt == DIV[CW-1:0] - 1'b1) begin
                cnt <= 0;
                tx  <= shifter[0];
                shifter <= {1'b1, shifter[9:1]};
                if (bitno == 4'd9) ready <= 1'b1;
                bitno <= bitno + 1'b1;
            end else begin
                cnt <= cnt + 1'b1;
            end
        end
    end
endmodule
