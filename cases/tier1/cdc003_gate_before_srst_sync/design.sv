// Mutant of fx_cdc001_good_srst_2ff: two ca flops AND together ahead of
// the chain. The cb reset mux still belongs to the head flop, but the
// AND is source-domain logic before it, so CDC-003 fires once per
// source path (src_q, en_q), both at the head stage.
module cdc003_gate_before_srst_sync (
    input  logic ca,
    input  logic cb,
    input  logic d,
    input  logic en,
    input  logic rst,
    output logic q
);
  logic src_q, en_q, s1_q, s2_q;

  always_ff @(posedge ca) src_q <= d;
  always_ff @(posedge ca) en_q <= en;
  always_ff @(posedge cb) begin
    if (rst) s1_q <= 1'b0;
    else s1_q <= src_q & en_q;
  end
  always_ff @(posedge cb) begin
    if (rst) s2_q <= 1'b0;
    else s2_q <= s1_q;
  end
  assign q = s2_q;
endmodule
