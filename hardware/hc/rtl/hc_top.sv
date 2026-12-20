// ============================================================================
// hc_top.sv — UPduino v3 (iCE40UP5K-SG48) top: UART frame in, cascade, frame out
// ============================================================================
// Serial link is the board's own FT232H in UART mode, no extra wires:
//   FT232H TXD (ADBUS0) -> pin 15 (uart_rx)      FT232H RXD (ADBUS1) <- pin 14 (uart_tx)
// Pin 16 is the flash chip select; it is held high so the flash stays quiet.
//
// Request  (13 bytes): 0xC5, A[0..5], B[0..5]      little-endian, bit i = shell i
// Reply    ( 9 bytes): 0x5C, R[0..5], fires, status
//   status = {overflow, saturated, timeout, sweeps[4:0]}
// A request that stalls for about 22 ms mid-frame is dropped.
// ============================================================================

`default_nettype none

module hc_top (
    input  wire uart_rx,
    output wire uart_tx,
    output wire spi_ss
);
    localparam DIV = 104;                   // 12 MHz / 115200

    wire clk;
    SB_HFOSC #(.CLKHF_DIV("0b10")) osc (    // 48 MHz / 4 = 12 MHz
        .CLKHFPU(1'b1), .CLKHFEN(1'b1), .CLKHF(clk)
    );

    assign spi_ss = 1'b1;

    reg [7:0] por = 8'd0;
    wire rst = ~por[7];
    always @(posedge clk) if (rst) por <= por + 8'd1;

    // ---- receive ---------------------------------------------------------
    wire [7:0] rx_data;
    wire       rx_valid;
    hc_uart_rx #(.DIV(DIV)) u_rx (.clk(clk), .rx_pin(uart_rx), .data(rx_data), .valid(rx_valid));

    reg [95:0] rxbuf;
    reg [3:0]  rx_idx;
    reg [18:0] gap;
    reg        c_start;

    // ---- cascade ---------------------------------------------------------
    wire        c_done;
    wire [48:0] c_r;
    wire [7:0]  c_fires;
    wire [4:0]  c_sweeps;
    wire        c_ovf, c_sat, c_to;

    hc_cascade u_cascade (
        .clk(clk), .rst(rst), .start(c_start),
        .a({1'b0, rxbuf[47:0]}), .b({1'b0, rxbuf[95:48]}),
        .done(c_done), .r(c_r), .fires(c_fires), .sweeps(c_sweeps),
        .f_overflow(c_ovf), .f_sat(c_sat), .f_timeout(c_to)
    );

    // ---- transmit --------------------------------------------------------
    reg  [71:0] txbuf;
    reg  [3:0]  tx_left;
    reg         tx_start;
    reg  [7:0]  tx_data;
    wire        tx_busy;
    hc_uart_tx #(.DIV(DIV)) u_tx (.clk(clk), .data(tx_data), .start(tx_start),
                                  .tx_pin(uart_tx), .busy(tx_busy));

    always @(posedge clk) begin
        if (rst) begin
            rxbuf <= 96'd0; rx_idx <= 4'd0; gap <= 19'd0; c_start <= 1'b0;
            txbuf <= 72'd0; tx_left <= 4'd0; tx_start <= 1'b0; tx_data <= 8'd0;
        end else begin
            c_start <= 1'b0;

            if (rx_valid) begin
                gap <= 19'd0;
                if (rx_idx == 4'd0) begin
                    if (rx_data == 8'hC5) rx_idx <= 4'd1;
                end else begin
                    rxbuf <= {rx_data, rxbuf[95:8]};
                    if (rx_idx == 4'd12) begin
                        rx_idx  <= 4'd0;
                        c_start <= 1'b1;
                    end else begin
                        rx_idx <= rx_idx + 4'd1;
                    end
                end
            end else if (rx_idx != 4'd0) begin
                if (gap[18]) rx_idx <= 4'd0;
                else         gap <= gap + 19'd1;
            end

            if (c_done) begin
                txbuf   <= {c_ovf, c_sat, c_to, c_sweeps, c_fires, c_r[47:0], 8'h5C};
                tx_left <= 4'd9;
            end else if (tx_left != 4'd0 && !tx_busy && !tx_start) begin
                tx_start <= 1'b1;
                tx_data  <= txbuf[7:0];
                txbuf    <= {8'd0, txbuf[71:8]};
                tx_left  <= tx_left - 4'd1;
            end else begin
                tx_start <= 1'b0;
            end
        end
    end
endmodule
