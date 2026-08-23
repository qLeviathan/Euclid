module caslo_trace_fifo #(
  parameter int WIDTH = 208,
  parameter int DEPTH = 64,
  localparam int AW = $clog2(DEPTH)
)(
  input  logic clk, reset_n,
  input  logic in_valid,
  output logic in_ready,
  input  logic [WIDTH-1:0] in_data,
  output logic out_valid,
  input  logic out_ready,
  output logic [WIDTH-1:0] out_data,
  output logic overflow
);
  logic [WIDTH-1:0] mem [0:DEPTH-1];
  logic [AW-1:0] wptr, rptr;
  logic [AW:0] count;
  assign in_ready = (count < DEPTH);
  assign out_valid = (count != 0);
  assign out_data = mem[rptr];
  always_ff @(posedge clk or negedge reset_n) begin
    if (!reset_n) begin wptr<='0; rptr<='0; count<='0; overflow<=1'b0; end
    else begin
      overflow <= 1'b0;
      case ({in_valid && in_ready, out_valid && out_ready})
        2'b10: begin mem[wptr] <= in_data; wptr <= wptr + 1'b1; count <= count + 1'b1; end
        2'b01: begin rptr <= rptr + 1'b1; count <= count - 1'b1; end
        2'b11: begin mem[wptr] <= in_data; wptr <= wptr + 1'b1; rptr <= rptr + 1'b1; end
        default: if (in_valid && !in_ready) overflow <= 1'b1;
      endcase
      if (in_valid && !in_ready) overflow <= 1'b1;
    end
  end
endmodule
