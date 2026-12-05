// Mutant of fx_cdc001_good_bufchain: two src_clk flops OR together ahead
// of the buffered 2FF chain. CDC-003 fires once per source path
// (src_q, alt_q), both at the head stage sync_1.
module cdc003_gate_before_bufchain (
    input  logic src_clk,
    input  logic dst_clk,
    input  logic rst_n,
    input  logic d_in,
    input  logic alt_in,
    output logic q_out
);
    logic src_q, alt_q;
    always_ff @(posedge src_clk or negedge rst_n) begin
        if (!rst_n) begin
            src_q <= 1'b0;
            alt_q <= 1'b0;
        end else begin
            src_q <= d_in;
            alt_q <= alt_in;
        end
    end

    logic sync_1;
    always_ff @(posedge dst_clk or negedge rst_n) begin
        if (!rst_n) sync_1 <= 1'b0;
        else        sync_1 <= src_q | alt_q;
    end

    logic sync_1b;
    buf (sync_1b, sync_1);

    logic sync_2;
    always_ff @(posedge dst_clk or negedge rst_n) begin
        if (!rst_n) sync_2 <= 1'b0;
        else        sync_2 <= sync_1b;
    end

    assign q_out = sync_2;
endmodule
