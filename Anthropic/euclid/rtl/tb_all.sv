// Self-checking testbench: golden vectors from the mathematical oracle.
`timescale 1ns/1ps
module tb_all;
    reg clk = 0; always #5 clk = ~clk;
    reg rst = 1;

    // ---- canonicalizer ----
    reg          c_start = 0;
    reg  [63:0]  c_in;
    wire [63:0]  c_state;
    wire         c_busy, c_done;
    wire [7:0]   c_firings;
    canonicalizer #(.W(64)) CAN (.clk(clk), .rst(rst), .start(c_start),
        .in_state(c_in), .state(c_state), .busy(c_busy), .done(c_done),
        .firings(c_firings));

    // ---- fold_append ----
    reg           f_en = 0;
    reg  [255:0]  f_tape; reg [15:0] f_len;
    reg  [31:0]   f_code; reg [5:0]  f_clen;
    wire [255:0]  f_tape_o; wire [15:0] f_len_o;
    fold_append #(.TW(256)) FLD (.clk(clk), .rst(rst), .en(f_en),
        .tape_in(f_tape), .len_in(f_len), .code(f_code), .code_len(f_clen),
        .tape_out(f_tape_o), .len_out(f_len_o));

    // ---- resolver ----
    reg  [7:0]    r_valid;
    reg  [127:0]  r_count; reg [63:0] r_dist; reg [135:0] r_tid;
    wire [2:0]    r_win; wire r_any;
    resolver RSV (.valid(r_valid), .count(r_count),
        .kdist(r_dist), .tid(r_tid), .win_idx(r_win), .hit(r_any));

    integer fh, rc, npass, nfail, vec;
    reg [8*16-1:0] tag;
    reg [63:0] a, b;
    reg [255:0] tp; reg [63:0] w1, w2, w3, w4;
    integer i, cyc;
    reg [63:0] exp64; reg [15:0] expl; reg [2:0] expw;
    reg [255:0] expt;

    initial begin
        npass = 0; nfail = 0; vec = 0;
        rst = 1; repeat (2) @(posedge clk); rst = 0;
        fh = $fopen("vectors/golden.txt", "r");
        if (fh == 0) begin $display("NO VECTOR FILE"); $finish; end
        while (!$feof(fh)) begin
            rc = $fscanf(fh, "%s", tag);
            if (rc != 1) begin
                ;
            end else if (tag == "CAN") begin
                rc = $fscanf(fh, "%h %h %d", a, exp64, cyc);
                @(negedge clk); c_in = a; c_start = 1;
                @(negedge clk); c_start = 0;
                i = 0;
                while (!c_done && i < 200) begin @(posedge clk); i = i + 1; end
                vec = vec + 1;
                if (c_state === exp64 && c_firings == cyc[7:0]) npass = npass + 1;
                else begin nfail = nfail + 1;
                    $display("CAN FAIL in=%h got=%h exp=%h fir=%0d expfir=%0d",
                             a, c_state, exp64, c_firings, cyc); end
            end else if (tag == "FLD") begin
                rc = $fscanf(fh, "%h %d %h %d %h %d",
                               tp, w1, w2, w3, expt, expl);
                @(negedge clk);
                f_tape = tp; f_len = w1[15:0]; f_code = w2[31:0];
                f_clen = w3[5:0]; f_en = 1;
                @(negedge clk); f_en = 0; @(posedge clk);
                vec = vec + 1;
                if (f_tape_o === expt && f_len_o == expl) npass = npass + 1;
                else begin nfail = nfail + 1;
                    $display("FLD FAIL got=%h/%0d exp=%h/%0d",
                             f_tape_o, f_len_o, expt, expl); end
            end else if (tag == "RSV") begin
                rc = $fscanf(fh, "%h %h %h %h %d",
                               w1, r_count[127:64], r_count[63:0], w2, expw);
                r_valid = w1[7:0];
                r_dist  = w2;
                rc = $fscanf(fh, "%h %h", r_tid[135:68], r_tid[67:0]);
                #1;
                vec = vec + 1;
                if (r_win === expw) npass = npass + 1;
                else begin nfail = nfail + 1;
                    $display("RSV FAIL got=%0d exp=%0d", r_win, expw); end
            end
        end
        $display("VECTORS=%0d PASS=%0d FAIL=%0d %s", vec, npass, nfail,
                 (nfail == 0 && vec > 0) ? "ALL-PASS" : "FAILURES");
        $finish;
    end
endmodule
