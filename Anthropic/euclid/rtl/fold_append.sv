// euclid fold_append ? the append-only tape primitive (Book XV).
// tape' = tape | (code << len);  len' = len + code_len.
// No previously written bit is ever addressed again: the entire energy
// argument of the fold is this OR into fresh cells.
`timescale 1ns/1ps
module fold_append #(parameter TW = 256) (
    input  wire          clk,
    input  wire          rst,
    input  wire          en,
    input  wire [TW-1:0] tape_in,
    input  wire [15:0]   len_in,
    input  wire [31:0]   code,
    input  wire [5:0]    code_len,
    output reg  [TW-1:0] tape_out,
    output reg  [15:0]   len_out
);
    always @(posedge clk) begin
        if (rst) begin
            tape_out <= {TW{1'b0}}; len_out <= 16'd0;
        end else if (en) begin
            tape_out <= tape_in | ({{TW-32{1'b0}}, code} << len_in);
            len_out  <= len_in + {10'd0, code_len};
        end
    end
endmodule
