// Mutant of fx_cdc001_good_srst_2ff: src_q also feeds a second chain
// with the same cb synchronous reset. The two chains resolve on their
// own edges and their outputs stay apart, so CDC-024 flags the fanout
// at src_q and nothing recombines for CDC-005.
module cdc024_fanout_srst_chains (
    input  logic ca,
    input  logic cb,
    input  logic d,
    input  logic rst,
    output logic q,
    output logic r
);
  logic src_q, s1_q, s2_q, t1_q, t2_q;

  always_ff @(posedge ca) src_q <= d;
  always_ff @(posedge cb) begin
    if (rst) begin
      s1_q <= 1'b0;
      s2_q <= 1'b0;
      t1_q <= 1'b0;
      t2_q <= 1'b0;
    end else begin
      s1_q <= src_q;
      s2_q <= s1_q;
      t1_q <= src_q;
      t2_q <= t1_q;
    end
  end
  assign q = s2_q;
  assign r = t2_q;
endmodule
