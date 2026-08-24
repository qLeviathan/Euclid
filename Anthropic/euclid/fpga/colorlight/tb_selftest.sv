// tb_selftest.sv — the self-test top, proved in simulation before any flash.
//
// Runs the identical module the bitstream carries, with the identical vector
// ROMs, and requires: completion, zero failures, all 120 passes, LED held
// low (steady = every vector matched). DIV is shrunk so the run is fast; the
// UART path still exercises framing.
`timescale 1ns/1ps
module tb_selftest;
    reg clk = 0;
    always #20 clk = ~clk;                    // 25 MHz
    wire led, uart;
    selftest_top #(.W(45), .NVEC(120), .DIV(4)) dut
        (.clk(clk), .led(led), .uart_tx_pin(uart));
    integer cycles = 0;
    always @(posedge clk) begin
        cycles = cycles + 1;
        if (cycles > 2_000_000) begin
            $display("FAIL: self-test did not complete");
            $finish;
        end
        if (dut.complete) begin
            if (dut.fail == 16'd0 && dut.pass == 16'd120 && led == 1'b0) begin
                $display("VECTORS 120 PASS 120 FAIL 0 FIRINGS %0d  ALL-PASS",
                         dut.fired);
                $finish;
            end else if (dut.fail != 16'd0) begin
                $display("FAIL: %0d vectors disagreed", dut.fail);
                $finish;
            end
        end
    end
endmodule
