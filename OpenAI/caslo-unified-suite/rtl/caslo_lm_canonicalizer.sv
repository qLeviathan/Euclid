module caslo_lm_canonicalizer #(
    parameter int WIDTH = 2048,
    parameter int POS_W = $clog2(WIDTH)
) (
    input  logic             clk,
    input  logic             rst_n,

    input  logic             inject_valid,
    output logic             inject_ready,
    input  logic [POS_W-1:0] inject_pos,
    input  logic [1:0]       inject_mag,

    output logic             trace_valid,
    input  logic             trace_ready,
    output logic [7:0]       trace_rule,      // 1 inject, 2 split, 3 carry, 4 commit
    output logic [POS_W-1:0] trace_pos,
    output logic [1:0]       trace_before,
    output logic [1:0]       trace_after,
    output logic [31:0]      trace_cycle,

    output logic             commit_valid,
    output logic [WIDTH-1:0] canonical_bits
);
    typedef enum logic [1:0] {S_IDLE, S_SCAN, S_EMIT_COMMIT} state_t;
    state_t fsm;

    logic [1:0] digit [0:WIDTH-1];
    logic [POS_W-1:0] scan_pos;
    logic [31:0] cycle_count;
    integer i;

    generate
        genvar g;
        for (g=0; g<WIDTH; g=g+1) begin : GEN_BITS
            always_comb canonical_bits[g] = digit[g][0];
        end
    endgenerate

    always_comb begin
        inject_ready = (fsm == S_IDLE) && (!trace_valid || trace_ready);
        commit_valid = (fsm == S_EMIT_COMMIT) && trace_valid && trace_ready;
    end

    task automatic clear_trace;
        begin
            trace_valid  <= 1'b0;
            trace_rule   <= 8'd0;
            trace_pos    <= '0;
            trace_before <= '0;
            trace_after  <= '0;
            trace_cycle  <= cycle_count;
        end
    endtask

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            fsm <= S_IDLE;
            scan_pos <= '0;
            cycle_count <= 32'd0;
            trace_valid <= 1'b0;
            trace_rule <= 8'd0;
            trace_pos <= '0;
            trace_before <= '0;
            trace_after <= '0;
            trace_cycle <= '0;
            for (i=0; i<WIDTH; i=i+1) digit[i] <= 2'd0;
        end else begin
            if (trace_valid && trace_ready)
                trace_valid <= 1'b0;

            case (fsm)
                S_IDLE: begin
                    scan_pos <= '0;
                    cycle_count <= 32'd0;
                    if (inject_valid && inject_ready) begin
                        trace_valid  <= 1'b1;
                        trace_rule   <= 8'd1;
                        trace_pos    <= inject_pos;
                        trace_before <= digit[inject_pos];
                        trace_after  <= digit[inject_pos] + inject_mag;
                        trace_cycle  <= 32'd0;
                        digit[inject_pos] <= digit[inject_pos] + inject_mag;
                        fsm <= S_SCAN;
                    end
                end

                S_SCAN: begin
                    if (!trace_valid || trace_ready) begin
                        // Multiplicity rewrite has priority over adjacency.
                        if (scan_pos < WIDTH-2 && digit[scan_pos] >= 2) begin
                            trace_valid  <= 1'b1;
                            trace_rule   <= 8'd2;
                            trace_pos    <= scan_pos;
                            trace_before <= digit[scan_pos];
                            trace_after  <= digit[scan_pos] - 2;
                            trace_cycle  <= cycle_count + 1;
                            digit[scan_pos] <= digit[scan_pos] - 2;
                            if (scan_pos == 0) begin
                                digit[1] <= digit[1] + 1;
                            end else if (scan_pos == 1) begin
                                digit[0] <= digit[0] + 1;
                                digit[2] <= digit[2] + 1;
                            end else begin
                                digit[scan_pos-2] <= digit[scan_pos-2] + 1;
                                digit[scan_pos+1] <= digit[scan_pos+1] + 1;
                            end
                            cycle_count <= cycle_count + 1;
                            scan_pos <= '0; // conservative serial rescan; semantic reference path
                        end else if (scan_pos < WIDTH-2 && digit[scan_pos] >= 1 && digit[scan_pos+1] >= 1) begin
                            trace_valid  <= 1'b1;
                            trace_rule   <= 8'd3;
                            trace_pos    <= scan_pos;
                            trace_before <= digit[scan_pos];
                            trace_after  <= digit[scan_pos] - 1;
                            trace_cycle  <= cycle_count + 1;
                            digit[scan_pos]   <= digit[scan_pos] - 1;
                            digit[scan_pos+1] <= digit[scan_pos+1] - 1;
                            digit[scan_pos+2] <= digit[scan_pos+2] + 1;
                            cycle_count <= cycle_count + 1;
                            scan_pos <= '0;
                        end else if (scan_pos >= WIDTH-3) begin
                            fsm <= S_EMIT_COMMIT;
                        end else begin
                            scan_pos <= scan_pos + 1'b1;
                        end
                    end
                end

                S_EMIT_COMMIT: begin
                    if (!trace_valid || trace_ready) begin
                        trace_valid  <= 1'b1;
                        trace_rule   <= 8'd4;
                        trace_pos    <= '0;
                        trace_before <= '0;
                        trace_after  <= '0;
                        trace_cycle  <= cycle_count;
                        fsm <= S_IDLE;
                    end
                end
            endcase
        end
    end
endmodule
