// Mutant of cdc001_synced_clean: the first stage is clocked by clk_a,
// the source clock. a -> s1 is now a same-domain hop, and s1 crosses
// into clk_b with q as its only stage: CDC-001 at q.
module cdc001_stage_on_src_clock (
    input  logic clk_a,
    input  logic clk_b,
    input  logic d,
    output logic q
);
    logic a, s1;
    always_ff @(posedge clk_a) a <= d;
    always_ff @(posedge clk_a) s1 <= a;
    always_ff @(posedge clk_b) q <= s1;
endmodule
