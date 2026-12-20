// ============================================================================
// hc_cascade.sv — cascade of one shell vector with a multiplicity counter
// ============================================================================
// Input : two fibbinary shell vectors A, B (bit i = shell i, shells 2..44).
// State : a 3-bit multiplicity count per shell, held as three bit planes
//         p2,p1,p0 (count at shell i = {p2[i],p1[i],p0[i]}), shells 2..48.
// Output: the canonical fibbinary vector of A+B on shells 2..46.
//
// Rewrite rules (EQUATIONS/05_cascade/cascade_rule.md, doubling_rule.md):
//   R1 (adjacency carry):  F(k) + F(k+1) = F(k+2)
//   R3 (doubling, k>=2):   2*F(k)        = F(k+1) + F(k-2)
// Low edge of the lattice, both mass-exact:
//   k=3: 2*F(3) = F(4) + F(1), and F(1) = F(2), so the low unit goes to shell 2.
//   k=2: 2*F(2) = F(3) + F(0), and F(0) = 0,    so nothing goes down.
//
// Order: one redex per clock. A sweep walks k from 46 down to 2; at each k
// R1 is tried first, R3 otherwise. Sweeps repeat until one fires nothing.
// The CUDA model in host/hc_model.py uses the same order, so the fire and
// sweep counts must match it exactly, not only the result.
//
// Multi-bit counter instead of a single collision bit: R1 and R3 landing on
// one shell can push its count past 2 (CLAUDE.md, conservation laws).
// Shells 47 and 48 are guard cells; anything left there sets f_overflow.
//
// No multiply, no modulo, no xor operator, no memory block: flip-flops only.
// ============================================================================

`default_nettype none

module hc_cascade (
    input  wire        clk,
    input  wire        rst,
    input  wire        start,
    input  wire [48:0] a,
    input  wire [48:0] b,
    output reg         done,
    output wire [48:0] r,
    output reg  [7:0]  fires,
    output reg  [4:0]  sweeps,
    output wire        f_overflow,
    output reg         f_sat,
    output reg         f_timeout
);
    localparam SHELL_LO = 2;
    localparam SHELL_HI = 46;
    localparam IN_HI    = 44;
    localparam TOP      = 48;

    reg [48:0] p0, p1, p2;
    reg [5:0]  k;
    reg        run;
    reg        fired;

    wire [5:0] kp1 = k + 6'd1;
    wire [5:0] kp2 = k + 6'd2;
    wire [5:0] km2 = k - 6'd2;

    wire [2:0] mk  = {p2[k],   p1[k],   p0[k]};
    wire [2:0] mk1 = {p2[kp1], p1[kp1], p0[kp1]};

    wire r1 = run & (|mk) & (|mk1);
    wire r3 = run & ~r1 & (mk[2] | mk[1]);

    wire       dn_en  = r3 & (k >= 6'd3);
    wire [5:0] dn_idx = (k == 6'd3) ? 6'd2 : km2;

    reg [48:0] n0, n1, n2;
    reg        sat_any;
    reg [2:0]  c, d;
    integer    i;

    always @(*) begin
        n0 = p0;
        n1 = p1;
        n2 = p2;
        sat_any = 1'b0;
        for (i = SHELL_LO; i <= TOP; i = i + 1) begin
            c = {p2[i], p1[i], p0[i]};
            d = c;
            if (r1 && (i == k || i == kp1))
                d = c - 3'd1;
            else if (r3 && i == k)
                d = c - 3'd2;
            else if ((r1 && i == kp2) || (r3 && i == kp1) || (dn_en && i == dn_idx)) begin
                if (c == 3'd7) sat_any = 1'b1;
                else           d = c + 3'd1;
            end
            n0[i] = d[0];
            n1[i] = d[1];
            n2[i] = d[2];
        end
    end

    assign r          = p0;
    assign f_overflow = p0[48] | p0[47] | p1[48] | p1[47] | p2[48] | p2[47];

    always @(posedge clk) begin
        if (rst) begin
            p0 <= 49'd0; p1 <= 49'd0; p2 <= 49'd0;
            k <= 6'd0; run <= 1'b0; fired <= 1'b0; done <= 1'b0;
            fires <= 8'd0; sweeps <= 5'd0; f_sat <= 1'b0; f_timeout <= 1'b0;
        end else begin
            done <= 1'b0;
            if (start) begin
                for (i = 0; i <= TOP; i = i + 1) begin
                    if (i >= SHELL_LO && i <= IN_HI) begin
                        p0[i] <= (a[i] | b[i]) & ~(a[i] & b[i]);   // count 1
                        p1[i] <= a[i] & b[i];                      // count 2
                    end else begin
                        p0[i] <= 1'b0;
                        p1[i] <= 1'b0;
                    end
                    p2[i] <= 1'b0;
                end
                k <= SHELL_HI; run <= 1'b1; fired <= 1'b0;
                fires <= 8'd0; sweeps <= 5'd0; f_sat <= 1'b0; f_timeout <= 1'b0;
            end else if (run) begin
                p0 <= n0; p1 <= n1; p2 <= n2;
                if (sat_any) f_sat <= 1'b1;
                if ((r1 | r3) && fires != 8'hFF) fires <= fires + 8'd1;
                if (k == SHELL_LO) begin
                    if (fired | r1 | r3) begin
                        if (sweeps == 5'd31) begin
                            f_timeout <= 1'b1; run <= 1'b0; done <= 1'b1;
                        end else begin
                            sweeps <= sweeps + 5'd1;
                            k <= SHELL_HI; fired <= 1'b0;
                        end
                    end else begin
                        run <= 1'b0; done <= 1'b1;
                    end
                end else begin
                    k <= k - 6'd1;
                    if (r1 | r3) fired <= 1'b1;
                end
            end
        end
    end
endmodule
