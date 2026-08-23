// Board-independent integration shell. Connect the canonicalizer's real commit signals here.
module caslo_harness_top #(
  parameter int CLK_HZ=100_000_000,
  parameter int BAUD=3_000_000
)(
  input logic clk, reset_n,
  input logic rule_commit_valid,
  input logic [31:0] event_id,
  input logic [15:0] cycle_id,
  input logic [7:0] rule_id,
  input logic [15:0] position,
  input logic [7:0] before_digit, after_digit,
  input logic [15:0] aux_a, aux_b, frontier_size,
  input logic [31:0] state_hash32,
  output logic uart_tx,
  output logic trace_stall,
  output logic trace_overflow
);
  logic tap_valid,tap_ready,fifo_valid,fifo_ready; logic [207:0] tap_data,fifo_data;
  caslo_trace_tap tap(.clk,.reset_n,.rule_commit_valid,.event_id,.cycle_id,.rule_id,.position,
    .before_digit,.after_digit,.aux_a,.aux_b,.frontier_size,.state_hash32,
    .trace_valid(tap_valid),.trace_ready(tap_ready),.trace_data(tap_data),.stalled(trace_stall));
  caslo_trace_fifo #(.WIDTH(208),.DEPTH(64)) fifo(.clk,.reset_n,.in_valid(tap_valid),.in_ready(tap_ready),
    .in_data(tap_data),.out_valid(fifo_valid),.out_ready(fifo_ready),.out_data(fifo_data),.overflow(trace_overflow));
  caslo_uart_trace_tx #(.CLK_HZ(CLK_HZ),.BAUD(BAUD)) tx(.clk,.reset_n,.rec_valid(fifo_valid),.rec_ready(fifo_ready),
    .rec_data(fifo_data),.tx(uart_tx));
endmodule
