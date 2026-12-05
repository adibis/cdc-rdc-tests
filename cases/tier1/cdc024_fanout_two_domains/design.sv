// Mutant of cdc001_synced_clean: the source also feeds a second 2FF
// chain in a third clock, clk_c. One source bit reaches two
// synchronizer chains, so CDC-024 flags the fanout at a; the outputs
// live in different domains and never recombine here.
module cdc024_fanout_two_domains (
    input  logic clk_a,
    input  logic clk_b,
    input  logic clk_c,
    input  logic d,
    output logic q,
    output logic r
);
    logic a, s1, t1;
    always_ff @(posedge clk_a) a <= d;
    always_ff @(posedge clk_b) s1 <= a;
    always_ff @(posedge clk_b) q <= s1;
    always_ff @(posedge clk_c) t1 <= a;
    always_ff @(posedge clk_c) r <= t1;
endmodule
