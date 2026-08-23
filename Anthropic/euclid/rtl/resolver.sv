// euclid resolver ? the structural order ?_S in silicon (Book XI/XV).
// Ladder count desc > kernel |D| asc > address asc, realised as ONE unsigned
// comparison on the composite key {~count, D, tid}: min key wins.
// Pure combinational comparator tree over LANES candidates.
`timescale 1ns/1ps
module resolver (
    input  wire [7:0]     valid,
    input  wire [127:0]   count,
    input  wire [63:0]    kdist,
    input  wire [135:0]   tid,
    output wire [2:0]              win_idx,
    output wire                    hit
);
    wire [40:0] key [0:7];
    genvar g;
    generate
        for (g = 0; g < 8; g = g + 1) begin : keys
            assign key[g] = valid[g]
                ? {~count[g*16 +: 16], kdist[g*8 +: 8], tid[g*17 +: 17]}
                : 41'h1FFFFFFFFFF;
        end
    endgenerate
    // 3-level comparator tree for 8 lanes
    wire [40:0] k01 = (key[1] < key[0]) ? key[1] : key[0];
    wire [2:0]  i01 = (key[1] < key[0]) ? 3'd1 : 3'd0;
    wire [40:0] k23 = (key[3] < key[2]) ? key[3] : key[2];
    wire [2:0]  i23 = (key[3] < key[2]) ? 3'd3 : 3'd2;
    wire [40:0] k45 = (key[5] < key[4]) ? key[5] : key[4];
    wire [2:0]  i45 = (key[5] < key[4]) ? 3'd5 : 3'd4;
    wire [40:0] k67 = (key[7] < key[6]) ? key[7] : key[6];
    wire [2:0]  i67 = (key[7] < key[6]) ? 3'd7 : 3'd6;
    wire [40:0] k0123 = (k23 < k01) ? k23 : k01;
    wire [2:0]  i0123 = (k23 < k01) ? i23 : i01;
    wire [40:0] k4567 = (k67 < k45) ? k67 : k45;
    wire [2:0]  i4567 = (k67 < k45) ? i67 : i45;
    assign win_idx = (k4567 < k0123) ? i4567 : i0123;
    assign hit = |valid;
endmodule
