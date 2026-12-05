// Mutant of cdc001_synced_clean: a clk_a mux picks between two source
// flops on a flopped select before the 2FF chain. The mux can glitch
// as its inputs and select change across clk_a cycles, so CDC-003
// fires once per source path (a0, a1, sel_q), all at the head stage.
module cdc003_mux_before_sync (
    input  logic clk_a,
    input  logic clk_b,
    input  logic d0,
    input  logic d1,
    input  logic sel,
    output logic q
);
    logic a0, a1, sel_q, s1;
    always_ff @(posedge clk_a) a0 <= d0;
    always_ff @(posedge clk_a) a1 <= d1;
    always_ff @(posedge clk_a) sel_q <= sel;
    wire m = sel_q ? a1 : a0;
    always_ff @(posedge clk_b) s1 <= m;
    always_ff @(posedge clk_b) q <= s1;
endmodule
