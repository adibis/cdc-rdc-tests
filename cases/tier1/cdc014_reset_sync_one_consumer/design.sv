// Mutant of fx_rdc003_good_sync_reset_synced with the reset
// synchronizer cut to one flop. Its only load is q_dst's reset mux,
// and that mux feeds only q_dst, so q_dst is the second stage with a
// gate in front of it: CDC-014 at the head src_rst_meta. The reset
// source is now a local flop, so RDC-003 stays silent.
module cdc014_reset_sync_one_consumer (
    input  logic src_clk,
    input  logic dst_clk,
    input  logic global_rst_n,
    input  logic kill_req,
    input  logic d_in,
    output logic q_out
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

    logic q_dst;
    always_ff @(posedge dst_clk) begin
        if (src_rst_meta) q_dst <= 1'b0;
        else              q_dst <= d_in;
    end

    assign q_out = q_dst;

endmodule
