module caslo_uart_tx #(
  parameter int CLK_HZ = 100_000_000,
  parameter int BAUD = 3_000_000
)(
  input logic clk, reset_n,
  input logic [7:0] data,
  input logic valid,
  output logic ready,
  output logic tx
);
  localparam int DIV = (CLK_HZ + BAUD/2) / BAUD;
  logic [15:0] divcnt;
  logic [3:0] bitidx;
  logic [9:0] shreg;
  logic busy;
  assign ready = !busy;
  always_ff @(posedge clk or negedge reset_n) begin
    if (!reset_n) begin tx<=1'b1; busy<=1'b0; divcnt<='0; bitidx<='0; shreg<='1; end
    else begin
      if (!busy && valid) begin
        shreg <= {1'b1, data, 1'b0}; busy<=1'b1; divcnt<=DIV-1; bitidx<=0; tx<=1'b0;
      end else if (busy) begin
        if (divcnt==0) begin
          bitidx <= bitidx + 1'b1;
          divcnt <= DIV-1;
          shreg <= {1'b1, shreg[9:1]};
          tx <= shreg[1];
          if (bitidx==9) begin busy<=1'b0; tx<=1'b1; end
        end else divcnt <= divcnt - 1'b1;
      end
    end
  end
endmodule
