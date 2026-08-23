// euclid canonicalizer ? R1 relaxation to fibbinary fixpoint (Book XV).
//
// Mathematical operator: fire the HIGHEST adjacent pair (k,k+1) -> k+2.
// Schedule theorem (tensor/canonical.py): the landing site of the highest
// pair is always empty on a 0/1 register, so no multiplicity counter and no
// collision plane exist in this datapath. One firing per clock; done when
// the pair plane is zero. Semantics = reference by confluence.
//
// state:   W-bit fibbinary register (bit i = shell i+2)
// firing:  w' = (w & ~(hi | hi<<1)) | hi<<2
`timescale 1ns/1ps
module canonicalizer #(parameter W = 64) (
    input  wire         clk,
    input  wire         rst,
    input  wire         start,
    input  wire [W-1:0] in_state,
    output reg  [W-1:0] state,
    output reg          busy,
    output reg          done,
    output reg  [7:0]   firings
);
    wire [W-1:0] pairs = state & (state >> 1);

    // highest set bit of the pair plane (priority from the top)
    integer i;
    reg [W-1:0] hi;
    always @* begin
        hi = {W{1'b0}};
        for (i = W-1; i >= 0; i = i - 1)
            if (pairs[i] && hi == {W{1'b0}})
                hi = ({{W-1{1'b0}}, 1'b1} << i);
    end

    always @(posedge clk) begin
        if (rst) begin
            state <= {W{1'b0}}; busy <= 1'b0; done <= 1'b0; firings <= 8'd0;
        end else if (start) begin
            state <= in_state; busy <= 1'b1; done <= 1'b0; firings <= 8'd0;
        end else if (busy) begin
            if (pairs == {W{1'b0}}) begin
                busy <= 1'b0; done <= 1'b1;
            end else begin
                state   <= (state & ~(hi | (hi << 1))) | (hi << 2);
                firings <= firings + 8'd1;
            end
        end else
            done <= 1'b0;
    end
endmodule
