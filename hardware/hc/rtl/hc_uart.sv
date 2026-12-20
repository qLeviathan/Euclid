// ============================================================================
// hc_uart.sv — 8N1 receiver and transmitter
// ============================================================================
// Same structure as caslo_lm/rtl/uart_rx_core.sv and uart_tx_core.sv, with the
// bit-time counter widened to 8 bits so DIV = 104 fits (12 MHz / 115200).
// ============================================================================

`default_nettype none

module hc_uart_rx #(
    parameter DIV = 104
)(
    input  wire       clk,
    input  wire       rx_pin,
    output reg  [7:0] data,
    output reg        valid
);
    reg [1:0] rx_sync   = 2'b11;
    reg [7:0] clk_count = 8'd0;
    reg [3:0] bit_count = 4'd0;
    reg [7:0] shift_reg = 8'd0;
    reg       active    = 1'b0;

    initial begin
        data  = 8'd0;
        valid = 1'b0;
    end

    wire [7:0] div_full = DIV;
    wire [7:0] div_half = DIV >> 1;

    always @(posedge clk) rx_sync <= {rx_sync[0], rx_pin};

    always @(posedge clk) begin
        valid <= 1'b0;
        if (!active) begin
            if (rx_sync[1] == 1'b0) begin
                active    <= 1'b1;
                clk_count <= div_half;
                bit_count <= 4'd0;
            end
        end else if (clk_count == 8'd0) begin
            clk_count <= div_full - 8'd1;
            if (bit_count == 4'd0) begin
                if (rx_sync[1]) active <= 1'b0;          // false start
                else            bit_count <= 4'd1;
            end else if (bit_count <= 4'd8) begin
                shift_reg <= {rx_sync[1], shift_reg[7:1]};
                bit_count <= bit_count + 4'd1;
            end else begin
                data   <= shift_reg;
                valid  <= rx_sync[1];                    // stop bit must be high
                active <= 1'b0;
            end
        end else begin
            clk_count <= clk_count - 8'd1;
        end
    end
endmodule

module hc_uart_tx #(
    parameter DIV = 104
)(
    input  wire       clk,
    input  wire [7:0] data,
    input  wire       start,
    output reg        tx_pin,
    output wire       busy
);
    reg [7:0] clk_count = 8'd0;
    reg [3:0] bit_count = 4'd0;
    reg [9:0] shift_reg = 10'd0;
    reg       active    = 1'b0;

    initial tx_pin = 1'b1;

    wire [7:0] div_full = DIV;
    assign busy = active;

    always @(posedge clk) begin
        if (!active) begin
            if (start) begin
                shift_reg <= {1'b1, data, 1'b0};
                clk_count <= div_full - 8'd1;
                bit_count <= 4'd0;
                active    <= 1'b1;
                tx_pin    <= 1'b0;
            end
        end else if (clk_count == 8'd0) begin
            clk_count <= div_full - 8'd1;
            if (bit_count < 4'd9) begin
                bit_count <= bit_count + 4'd1;
                shift_reg <= {1'b1, shift_reg[9:1]};
                tx_pin    <= shift_reg[1];
            end else begin
                tx_pin <= 1'b1;
                active <= 1'b0;
            end
        end else begin
            clk_count <= clk_count - 8'd1;
        end
    end
endmodule
