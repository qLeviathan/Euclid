module caslo_trace_tap(
  input  logic clk, reset_n,
  input  logic rule_commit_valid,
  input  logic [31:0] event_id,
  input  logic [15:0] cycle_id,
  input  logic [7:0] rule_id,
  input  logic [15:0] position,
  input  logic [7:0] before_digit, after_digit,
  input  logic [15:0] aux_a, aux_b, frontier_size,
  input  logic [31:0] state_hash32,
  output logic trace_valid,
  input  logic trace_ready,
  output logic [207:0] trace_data,
  output logic stalled
);
  logic [31:0] seq;
  logic [207:0] hold;
  logic holding;
  assign trace_valid = holding;
  assign trace_data = hold;
  assign stalled = holding && !trace_ready;
  always_ff @(posedge clk or negedge reset_n) begin
    if (!reset_n) begin seq<='0; hold<='0; holding<=1'b0; end
    else begin
      if (holding && trace_ready) holding <= 1'b0;
      if (rule_commit_valid && (!holding || trace_ready)) begin
        hold <= {state_hash32, frontier_size, aux_b, aux_a, after_digit, before_digit,
                 position, 8'h00, rule_id, cycle_id, seq, event_id};
        seq <= seq + 1'b1;
        holding <= 1'b1;
      end
    end
  end
endmodule
