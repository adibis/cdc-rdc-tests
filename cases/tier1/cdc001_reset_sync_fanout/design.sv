// Mutant of fx_rdc003_good_sync_reset_synced with the reset
// synchronizer cut to one flop whose output resets two flops. Each
// consumer resolves a metastable head on its own, so one can take the
// reset while the other does not in the same cycle: no second stage,
// CDC-001 at the head src_rst_meta. RDC-003 stays silent: the reset
// source is a local flop.
module cdc001_reset_sync_fanout (
    input  logic src_clk,
    input  logic dst_clk,
    input  logic global_rst_n,
    input  logic kill_req,
    input  logic d0,
    input  logic d1,
    output logic q0,
    output logic q1
);

    logic src_rst;
    always_ff @(posedge src_clk or negedge global_rst_n) begin
        if (!global_rst_n) src_rst <= 1'b0;
        else               src_rst <= kill_req;
    end

    logic src_rst_meta;
    always_ff @(posedge dst_clk or negedge global_rst_n) begin
        if (!global_rst_n) src_rst_meta <= 1'b0;
        else               src_rst_meta <= src_rst;
    end

    always_ff @(posedge dst_clk) begin
        if (src_rst_meta) q0 <= 1'b0;
        else              q0 <= d0;
    end

    always_ff @(posedge dst_clk) begin
        if (src_rst_meta) q1 <= 1'b0;
        else              q1 <= d1;
    end

endmodule
