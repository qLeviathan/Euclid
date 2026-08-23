module caslo_uart_trace_tx #(
  parameter int CLK_HZ=100_000_000,
  parameter int BAUD=3_000_000
)(
  input  logic clk, reset_n,
  input  logic rec_valid,
  output logic rec_ready,
  input  logic [207:0] rec_data,
  output logic tx
);
  // Wire protocol: CA 51 | version=1 | type=1 | len=26 LE | frame_seq=u32 LE |
  //                26-byte trace payload | crc32(header+payload) u32 LE.
  localparam int BODY_BYTES = 36;
  localparam int FRAME_BYTES = 40;
  logic [207:0] hold;
  logic [5:0] idx;
  logic sending;
  logic [31:0] crc_work, crc_final;
  logic [7:0] uart_data;
  logic uart_valid, uart_ready;

  function automatic logic [31:0] crc32_byte(input logic [31:0] crc_in, input logic [7:0] data);
    logic [31:0] c;
    integer k;
    begin
      c = crc_in ^ data;
      for (k=0;k<8;k=k+1)
        c = c[0] ? ((c >> 1) ^ 32'hEDB88320) : (c >> 1);
      crc32_byte = c;
    end
  endfunction

  function automatic logic [7:0] body_byte(input logic [5:0] n, input logic [207:0] rec);
    logic [31:0] seq;
    begin
      seq = rec[63:32]; // event_seq field is also the frame sequence in protocol v1.
      case (n)
        0: body_byte = 8'hCA;
        1: body_byte = 8'h51;
        2: body_byte = 8'h01;
        3: body_byte = 8'h01;
        4: body_byte = 8'h1A;
        5: body_byte = 8'h00;
        6: body_byte = seq[7:0];
        7: body_byte = seq[15:8];
        8: body_byte = seq[23:16];
        9: body_byte = seq[31:24];
        default: body_byte = rec[(n-10)*8 +: 8];
      endcase
    end
  endfunction

  always_comb begin
    uart_valid = sending;
    if (idx < BODY_BYTES) uart_data = body_byte(idx, hold);
    else begin
      case (idx)
        36: uart_data = crc_final[7:0];
        37: uart_data = crc_final[15:8];
        38: uart_data = crc_final[23:16];
        default: uart_data = crc_final[31:24];
      endcase
    end
  end

  assign rec_ready = !sending;

  always_ff @(posedge clk or negedge reset_n) begin
    if(!reset_n) begin
      idx <= '0; sending <= 1'b0; hold <= '0;
      crc_work <= 32'hFFFFFFFF; crc_final <= '0;
    end else begin
      if(!sending && rec_valid) begin
        hold <= rec_data;
        idx <= 0;
        sending <= 1'b1;
        crc_work <= 32'hFFFFFFFF;
        crc_final <= '0;
      end else if(sending && uart_ready) begin
        if (idx < BODY_BYTES) begin
          if (idx == BODY_BYTES-1) begin
            crc_final <= crc32_byte(crc_work, body_byte(idx,hold)) ^ 32'hFFFFFFFF;
          end
          crc_work <= crc32_byte(crc_work, body_byte(idx,hold));
        end
        if(idx == FRAME_BYTES-1) begin
          sending <= 1'b0;
          idx <= 0;
        end else idx <= idx + 1'b1;
      end
    end
  end

  caslo_uart_tx #(.CLK_HZ(CLK_HZ),.BAUD(BAUD)) u_tx(
    .clk,.reset_n,.data(uart_data),.valid(uart_valid),.ready(uart_ready),.tx
  );
endmodule
