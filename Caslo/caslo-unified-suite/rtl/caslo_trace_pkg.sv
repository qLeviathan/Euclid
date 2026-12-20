package caslo_trace_pkg;
  typedef enum logic [7:0] {
    RULE_INJECT = 8'd1,
    RULE_SPLIT  = 8'd2,
    RULE_CARRY  = 8'd3,
    RULE_COMMIT = 8'd4,
    RULE_ERROR  = 8'hFF
  } rule_t;

  typedef struct packed {
    logic [31:0] event_id;
    logic [31:0] event_seq;
    logic [15:0] cycle;
    rule_t       rule_id;
    logic [7:0]  reserved;
    logic [15:0] position;
    logic [7:0]  before_digit;
    logic [7:0]  after_digit;
    logic [15:0] aux_a;
    logic [15:0] aux_b;
    logic [15:0] frontier_size;
    logic [31:0] state_hash32;
  } trace_record_t;
endpackage
