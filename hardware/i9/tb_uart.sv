`timescale 1ns/1ps
module tb_uart;
    localparam DIV=8;
    reg clk=0, rx=1;
    wire tx;
    always #1 clk = !clk;
    euclid_i9 #(.DIV(DIV)) dut(.clk(clk), .uart_rx(rx), .uart_tx_pin(tx));
    reg [375:0] requests [0:259];
    reg [647:0] responses [0:259];
    reg [9:0] word;
    reg [7:0] got;
    integer i,j,k;
    initial begin
        $readmemh("requests.mem", requests);
        $readmemh("responses.mem", responses);
        repeat(150) @(negedge clk);
        for(i=0;i<260;i=i+1) begin
            for(j=0;j<47;j=j+1) begin
                word = {1'b1, requests[i][j*8+:8], 1'b0};
                for(k=0;k<10;k=k+1) begin
                    rx = word[k];
                    repeat(DIV) @(negedge clk);
                end
            end
            for(j=0;j<81;j=j+1) begin
                @(negedge tx);
                repeat(DIV/2) @(negedge clk);
                if(tx !== 0) $fatal(1,"bad start");
                for(k=0;k<8;k=k+1) begin
                    repeat(DIV) @(negedge clk);
                    got[k] = tx;
                end
                repeat(DIV) @(negedge clk);
                if(tx !== 1 || got !== responses[i][j*8+:8])
                    $fatal(1,"frame %d byte %d got %h",i,j,got);
            end
            repeat(DIV*2) @(negedge clk);
        end
        $display("UART PASS 260 transactions");
        $finish;
    end
    initial #8000000 $fatal(1,"timeout");
endmodule
