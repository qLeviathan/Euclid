module caslo_lm_top #(
    parameter int WIDTH = 2048,
    parameter int POS_W = $clog2(WIDTH)
) (
    input logic clk,
    input logic rst_n,
    input logic inject_valid,
    output logic inject_ready,
    input logic [POS_W-1:0] inject_pos,
    input logic [1:0] inject_mag,
    output logic trace_valid,
    input logic trace_ready,
    output logic [7:0] trace_rule,
    output logic [POS_W-1:0] trace_pos,
    output logic [1:0] trace_before,
    output logic [1:0] trace_after,
    output logic [31:0] trace_cycle,
    output logic commit_valid,
    output logic [WIDTH-1:0] canonical_bits
);
    caslo_lm_canonicalizer #(.WIDTH(WIDTH),.POS_W(POS_W)) u_can (
        .clk,.rst_n,.inject_valid,.inject_ready,.inject_pos,.inject_mag,
        .trace_valid,.trace_ready,.trace_rule,.trace_pos,.trace_before,.trace_after,.trace_cycle,
        .commit_valid,.canonical_bits
    );
endmodule
