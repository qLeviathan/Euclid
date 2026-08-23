// CASLO local Zeckendorf rewrite engine - reference RTL shape.
// Coefficients are small unsigned integers during normalization.
// Semantic rules match caslo_harness.local_canonicalize().
module caslo_rewrite_engine #(
    parameter integer W = 64,
    parameter integer CW = 4
)(
    input  logic              clk,
    input  logic              rst,
    input  logic              start,
    input  logic [CW-1:0]     in_digit [0:W-1],
    output logic [CW-1:0]     out_digit[0:W-1],
    output logic              done,
    output logic [31:0]       event_count
);
    logic [CW-1:0] d[0:W+1];
    integer i;
    logic acted;

    always_ff @(posedge clk) begin
        if (rst) begin
            done <= 1'b0;
            event_count <= '0;
            for (i=0;i<W+2;i=i+1) d[i] <= '0;
        end else if (start) begin
            done <= 1'b0;
            event_count <= '0;
            for (i=0;i<W;i=i+1) d[i] <= in_digit[i];
            d[W] <= '0; d[W+1] <= '0;
        end else if (!done) begin
            acted = 1'b0;
            // Lowest-shell duplicate rewrite has priority.
            for (i=0;i<W;i=i+1) begin
                if (!acted && d[i] >= 2) begin
                    if (i == 0) begin
                        d[0] <= d[0] - 2; d[1] <= d[1] + 1;
                    end else if (i == 1) begin
                        d[1] <= d[1] - 2; d[0] <= d[0] + 1; d[2] <= d[2] + 1;
                    end else begin
                        d[i] <= d[i] - 2; d[i+1] <= d[i+1] + 1; d[i-2] <= d[i-2] + 1;
                    end
                    acted = 1'b1;
                    event_count <= event_count + 1;
                end
            end
            // Adjacency rewrite executes only when no duplicate was selected.
            if (!acted) begin
                for (i=0;i<W-1;i=i+1) begin
                    if (!acted && d[i] != 0 && d[i+1] != 0) begin
                        d[i] <= d[i] - 1; d[i+1] <= d[i+1] - 1; d[i+2] <= d[i+2] + 1;
                        acted = 1'b1;
                        event_count <= event_count + 1;
                    end
                end
            end
            if (!acted) begin
                done <= 1'b1;
                for (i=0;i<W;i=i+1) out_digit[i] <= d[i];
            end
        end
    end
endmodule
