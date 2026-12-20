module caslo_lm_candidate_resolver #(
    parameter int CANDIDATES = 8,
    parameter int TOKEN_W = 16,
    parameter int SUPPORT_W = 32,
    parameter int COST_W = 32,
    parameter int DEPTH_W = 16
) (
    input  logic [DEPTH_W-1:0]   context_depth [0:CANDIDATES-1],
    input  logic [SUPPORT_W-1:0] support       [0:CANDIDATES-1],
    input  logic [COST_W-1:0]    activity      [0:CANDIDATES-1],
    input  logic [COST_W-1:0]    cycles        [0:CANDIDATES-1],
    input  logic [TOKEN_W-1:0]   token_id      [0:CANDIDATES-1],
    output logic [$clog2(CANDIDATES)-1:0] winner
);
    integer i;
    always_comb begin
        winner = '0;
        for (i=1; i<CANDIDATES; i=i+1) begin
            if (context_depth[i] > context_depth[winner])
                winner = i[$clog2(CANDIDATES)-1:0];
            else if (context_depth[i] == context_depth[winner] && support[i] > support[winner])
                winner = i[$clog2(CANDIDATES)-1:0];
            else if (context_depth[i] == context_depth[winner] && support[i] == support[winner] && activity[i] < activity[winner])
                winner = i[$clog2(CANDIDATES)-1:0];
            else if (context_depth[i] == context_depth[winner] && support[i] == support[winner] && activity[i] == activity[winner] && cycles[i] < cycles[winner])
                winner = i[$clog2(CANDIDATES)-1:0];
            else if (context_depth[i] == context_depth[winner] && support[i] == support[winner] && activity[i] == activity[winner] && cycles[i] == cycles[winner] && token_id[i] < token_id[winner])
                winner = i[$clog2(CANDIDATES)-1:0];
        end
    end
endmodule
