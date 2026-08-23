// euclid top — one commit step in silicon: inject token mask into the
// register, relax to canonical, append the token code to the tape.
`timescale 1ns/1ps
module top (
    input  wire         clk,
    input  wire         rst,
    input  wire         start,
    input  wire [63:0]  tok_mask,
    input  wire [31:0]  tok_code,
    input  wire [5:0]   tok_code_len,
    input  wire [255:0] tape_in,
    input  wire [15:0]  tape_len_in,
    input  wire [63:0]  reg_in,
    output wire [63:0]  reg_out,
    output wire         done,
    output wire [255:0] tape_out,
    output wire [15:0]  tape_len_out
);
    wire busy; wire [7:0] firings;
    canonicalizer #(.W(64)) C (.clk(clk), .rst(rst), .start(start),
        .in_state(reg_in | tok_mask), .state(reg_out),
        .busy(busy), .done(done), .firings(firings));
    fold_append #(.TW(256)) F (.clk(clk), .rst(rst), .en(start),
        .tape_in(tape_in), .len_in(tape_len_in),
        .code(tok_code), .code_len(tok_code_len),
        .tape_out(tape_out), .len_out(tape_len_out));
endmodule
