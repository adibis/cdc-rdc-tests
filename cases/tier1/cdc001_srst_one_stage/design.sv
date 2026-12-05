// Mutant of fx_cdc001_good_srst_2ff: the second stage is gone. The
// cb-domain synchronous reset stays on the lone capture flop, which
// is now the whole chain: depth 1, CDC-001 at s1_q.
module cdc001_srst_one_stage (
    input  logic ca,
    input  logic cb,
    input  logic d,
    input  logic rst,
    output logic q
);
  logic src_q, s1_q;

  always_ff @(posedge ca) src_q <= d;
  always_ff @(posedge cb) begin
    if (rst) s1_q <= 1'b0;
    else s1_q <= src_q;
  end
  assign q = s1_q;
endmodule
