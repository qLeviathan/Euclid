// euclid/fpga/colorlight/fabric.sv — LANES independent canonicalizer lanes.
//
// One lane holds a W-bit fibbinary register and relaxes it to the canonical
// fixpoint by firing the HIGHEST adjacent pair, one firing per clock. The
// schedule theorem says the landing site of the highest pair is always empty
// on a 0/1 register, so a lane needs no multiplicity counter and no collision
// plane — which is exactly why a lane is cheap enough to replicate.
//
// LANES is taken at a Fibonacci number so the fabric's own capacity is quoted
// on the same axis as everything else it measures.
`timescale 1ns/1ps
module fabric #(parameter integer W = 45, parameter integer LANES = 89) (
    input  wire                  clk,
    input  wire                  rst,
    input  wire                  start,
    input  wire [W*LANES-1:0]    in_flat,
    output wire [W*LANES-1:0]    out_flat,
    output wire                  all_done,
    output wire [15:0]           total_firings
);
    wire [LANES-1:0] done_v, busy_v;
    wire [7:0] fire_v [0:LANES-1];
    reg  [15:0] acc;
    integer j;

    genvar i;
    generate
        for (i = 0; i < LANES; i = i + 1) begin : lane
            canonicalizer #(.W(W)) C (
                .clk(clk), .rst(rst), .start(start),
                .in_state(in_flat[W*i +: W]),
                .state(out_flat[W*i +: W]),
                .busy(busy_v[i]), .done(done_v[i]), .firings(fire_v[i]));
        end
    endgenerate

    assign all_done = &done_v;

    always @(posedge clk) begin
        if (rst) acc <= 16'd0;
        else if (all_done) begin
            acc = 16'd0;
            for (j = 0; j < LANES; j = j + 1) acc = acc + fire_v[j];
        end
    end
    assign total_firings = acc;
endmodule
