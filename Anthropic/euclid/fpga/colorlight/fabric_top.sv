// euclid/fpga/colorlight/fabric_top.sv — capacity study harness.
//
// LANES canonicalizer lanes are fed from an LFSR and their settled states are
// reduced to a single pin, so place-and-route sees the real fabric while the
// design still fits three I/O pins. The point of this wrapper is to measure
// what a lane actually costs on the part, rather than to estimate it.
`timescale 1ns/1ps
module fabric_top #(parameter integer W = 45, parameter integer LANES = 34)(
    input  wire clk,
    output wire led,
    output wire probe
);
    reg rst = 1'b1; reg [7:0] rc = 8'd0;
    always @(posedge clk) begin
        if (rc != 8'hFF) begin rc <= rc + 1'b1; rst <= 1'b1; end else rst <= 1'b0;
    end

    reg [W-1:0] lfsr = {W{1'b1}};
    always @(posedge clk)
        lfsr <= {lfsr[W-2:0], lfsr[W-1] ^ lfsr[W-2] ^ lfsr[W-6] ^ lfsr[W-8]};

    reg [W*LANES-1:0] seed;
    integer s;
    always @(posedge clk)
        for (s = 0; s < LANES; s = s + 1)
            seed[W*s +: W] <= lfsr ^ {W{1'b0}} ^ s[W-1:0];

    reg start = 1'b0;
    wire all_done;
    wire [W*LANES-1:0] out_flat;
    wire [15:0] fired;
    always @(posedge clk) start <= all_done | rst;

    fabric #(.W(W), .LANES(LANES)) FAB (
        .clk(clk), .rst(rst), .start(start), .in_flat(seed),
        .out_flat(out_flat), .all_done(all_done), .total_firings(fired));

    reg red;
    integer q;
    always @(posedge clk) begin
        red = 1'b0;
        for (q = 0; q < W*LANES; q = q + 1) red = red ^ out_flat[q];
    end
    assign probe = red;
    assign led   = ~fired[0];
endmodule
