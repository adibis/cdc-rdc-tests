// Mutant of fx_cdc001_good_bufchain: the second stage is gone, so the
// buffered first stage drives q_out directly. The buffer is wire and
// adds no depth: chain depth 1, CDC-001 at sync_1.
module cdc001_bufchain_one_stage (
    input  logic src_clk,
    input  logic dst_clk,
    input  logic rst_n,
    input  logic d_in,
    output logic q_out
);
    logic src_q;
    always_ff @(posedge src_clk or negedge rst_n) begin
        if (!rst_n) src_q <= 1'b0;
        else        src_q <= d_in;
    end

    logic sync_1;
    always_ff @(posedge dst_clk or negedge rst_n) begin
        if (!rst_n) sync_1 <= 1'b0;
        else        sync_1 <= src_q;
    end

    logic sync_1b;
    buf (sync_1b, sync_1);

    assign q_out = sync_1b;
endmodule
