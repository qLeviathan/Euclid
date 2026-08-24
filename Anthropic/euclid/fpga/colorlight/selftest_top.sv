// euclid/fpga/colorlight/selftest_top.sv — the board proves itself, then says so.
//
// The board holds 120 golden vectors that already pass in simulation and in
// the Python reference. On power-up it runs every one of them through the
// same canonicalizer the fabric replicates, compares against the stored
// answer, and reports:
//
//   LED (P11, active low)  lit steady  = every vector matched
//                          blinking    = at least one mismatch
//   UART (8N1)             one 8-byte record per second:
//                          'E','5', pass_count[15:0], fail_count[15:0],
//                          firings[15:0]
//
// This makes the FPGA claim a parity claim rather than a new one: the part
// agrees with an oracle that is already checked three other ways.
`timescale 1ns/1ps
module selftest_top #(
    parameter integer W    = 45,
    parameter integer NVEC = 120,
    parameter integer DIV  = 217          // 25 MHz / 217 = 115,207 baud
)(
    input  wire clk,                      // P6, 25 MHz
    output wire led,                      // P11, active low
    output wire uart_tx_pin
);
    reg [W-1:0] vin  [0:NVEC-1];
    reg [W-1:0] vout [0:NVEC-1];
    initial begin
        $readmemh("vectors_in.mem",  vin);
        $readmemh("vectors_out.mem", vout);
    end

    reg  rst = 1'b1;
    reg [7:0] rstc = 8'd0;
    always @(posedge clk) begin
        if (rstc != 8'hFF) begin rstc <= rstc + 1'b1; rst <= 1'b1; end
        else rst <= 1'b0;
    end

    reg  [15:0] idx = 16'd0, pass = 16'd0, fail = 16'd0, fired = 16'd0;
    reg         start = 1'b0, running = 1'b0, complete = 1'b0;
    wire [W-1:0] state;
    wire         busy, done;
    wire [7:0]   firings;

    canonicalizer #(.W(W)) C (
        .clk(clk), .rst(rst), .start(start), .in_state(vin[idx[7:0]]),
        .state(state), .busy(busy), .done(done), .firings(firings));

    always @(posedge clk) begin
        if (rst) begin
            idx <= 0; pass <= 0; fail <= 0; fired <= 0;
            start <= 1'b0; running <= 1'b0; complete <= 1'b0;
        end else if (!complete) begin
            if (!running) begin
                start <= 1'b1; running <= 1'b1;
            end else begin
                start <= 1'b0;
                if (done) begin
                    if (state == vout[idx[7:0]]) pass <= pass + 1'b1;
                    else                          fail <= fail + 1'b1;
                    fired   <= fired + firings;
                    running <= 1'b0;
                    if (idx == NVEC - 1) complete <= 1'b1;
                    else idx <= idx + 1'b1;
                end
            end
        end
    end

    // ---- LED: steady when clean, 2 Hz blink when any vector disagreed
    reg [24:0] tick = 25'd0;
    always @(posedge clk) tick <= tick + 1'b1;
    assign led = complete ? ((fail == 16'd0) ? 1'b0 : tick[23]) : 1'b1;

    // ---- UART: one record per second, MSB first
    reg  [2:0] byteno = 3'd0;
    reg        stb = 1'b0;
    reg  [7:0] payload;
    wire       ready;
    reg  [24:0] sec = 25'd0;
    reg        sending = 1'b0;

    always @(posedge clk) begin
        stb <= 1'b0;
        if (rst) begin sec <= 0; sending <= 1'b0; byteno <= 0; end
        else if (!sending) begin
            sec <= sec + 1'b1;
            if (sec == 25'd24_999_999) begin
                sec <= 0; sending <= 1'b1; byteno <= 3'd0;
            end
        end else if (ready && !stb) begin
            case (byteno)
                3'd0: payload <= "E";
                3'd1: payload <= "5";
                3'd2: payload <= pass[15:8];
                3'd3: payload <= pass[7:0];
                3'd4: payload <= fail[15:8];
                3'd5: payload <= fail[7:0];
                3'd6: payload <= fired[15:8];
                3'd7: payload <= fired[7:0];
            endcase
            stb    <= 1'b1;
            byteno <= byteno + 1'b1;
            if (byteno == 3'd7) sending <= 1'b0;
        end
    end

    uart_tx #(.DIV(DIV)) U (
        .clk(clk), .rst(rst), .stb(stb), .data(payload),
        .tx(uart_tx_pin), .ready(ready));
endmodule
