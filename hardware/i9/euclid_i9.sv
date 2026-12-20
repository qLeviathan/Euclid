// One request outstanding. The host supplies operands only, never answers.
// EQ + op + sequence (2) + operands (42). ER + same body + result (34).
// Serial fields are little-endian, 8N1, 25 MHz / 217 on the i9.
`timescale 1ns/1ps
module euclid_i9 #(parameter integer DIV=217)(
    input wire clk, input wire uart_rx, output wire uart_tx_pin
);
    reg [7:0] por = 0;
    wire rst = !por[7];
    always @(posedge clk) if (rst) por <= por + 1'b1;

    reg [1:0] sync = 3;
    reg [3:0] bit_no;
    reg [15:0] ticks;
    reg [7:0] data;
    reg valid, bad;
    always @(posedge clk) begin
        sync <= {sync[0], uart_rx};
        valid <= 0;
        bad <= 0;
        if (rst) bit_no <= 0;
        else if (bit_no == 0) begin
            if (!sync[1]) begin
                bit_no <= 1;
                ticks <= DIV/2-1;
            end
        end else if (ticks != 0) ticks <= ticks - 1'b1;
        else begin
            ticks <= DIV-1;
            bit_no <= bit_no + 1'b1;
            if (bit_no == 1) begin
                if (sync[1]) bit_no <= 0;
            end else if (bit_no == 10) begin
                valid <= sync[1];
                bad <= !sync[1];
                bit_no <= 0;
            end else data <= {sync[1], data[7:1]};
        end
    end

    localparam HEADER=0, MAGIC=1, BODY=2, EXECUTE=3, WAIT_RESULT=4, SEND=5;
    reg [2:0] phase;
    reg [6:0] index;
    reg [359:0] body;
    wire [7:0] op = body[7:0];
    wire [335:0] x = body[359:24];
    wire [63:0] canonical;
    wire [7:0] fires;
    wire done;
    canonicalizer #(.W(64)) can(
        .clk(clk), .rst(rst), .start(phase == EXECUTE && op == "C"),
        .in_state(x[63:0]), .state(canonical), .busy(), .done(done), .firings(fires));
    wire [255:0] tape;
    wire [15:0] len;
    fold_append #(.TW(256)) fld(
        .clk(clk), .rst(rst), .en(phase == EXECUTE && op == "F"),
        .tape_in(x[255:0]), .len_in(x[271:256]), .code(x[303:272]),
        .code_len(x[309:304]), .tape_out(tape), .len_out(len));
    wire [2:0] winner;
    wire hit;
    resolver rsv(.valid(x[7:0]), .count(x[135:8]), .kdist(x[199:136]),
                 .tid(x[335:200]), .win_idx(winner), .hit(hit));

    reg [647:0] reply;
    wire ready;
    uart_tx #(.DIV(DIV)) sender(
        .clk(clk), .rst(rst), .stb(phase == SEND && ready),
        .data(reply[7:0]), .tx(uart_tx_pin), .ready(ready));
    reg [22:0] gap;
    always @(posedge clk) begin
        if (rst || valid || phase == HEADER) gap <= 0;
        else gap <= gap + 1'b1;
        if (rst || (phase <= BODY && (bad || gap[22]))) phase <= HEADER;
        else case (phase)
            HEADER: if (valid && data == "E") phase <= MAGIC;
            MAGIC: if (valid) begin
                index <= 0;
                if (data == "Q") phase <= BODY;
                else if (data != "E") phase <= HEADER;
            end
            BODY: if (valid) begin
                body <= {data, body[359:8]};
                index <= index + 1'b1;
                if (index == 44) phase <= EXECUTE;
            end
            EXECUTE: phase <= WAIT_RESULT;
            WAIT_RESULT: if (op != "C" || done) begin
                index <= 0;
                phase <= SEND;
                reply[375:0] <= {body, "R", "E"};
                case (op)
                    "C": reply[647:376] <= {200'b0, fires, canonical};
                    "F": reply[647:376] <= {len, tape};
                    "R": reply[647:376] <= {268'b0, hit, winner};
                    default: phase <= HEADER;
                endcase
            end
            SEND: if (ready) begin
                reply <= {8'b0, reply[647:8]};
                index <= index + 1'b1;
                if (index == 80) phase <= HEADER;
            end
            default: phase <= HEADER;
        endcase
    end
endmodule
