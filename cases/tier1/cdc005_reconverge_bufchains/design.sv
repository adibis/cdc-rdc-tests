// Mutant of fx_cdc001_good_bufchain: src_q feeds two buffered chains,
// and a dst_clk mux recombines their outputs. Each chain resolves on
// its own edge, so the mux can see a pair src_q never held: CDC-005
// for the recombination and CDC-024 for the fanout, both at src_q.
module cdc005_reconverge_bufchains (
    input  logic src_clk,
    input  logic dst_clk,
    input  logic rst_n,
    input  logic d_in,
    input  logic pick,
    output logic q_out
);
    logic src_q;
    always_ff @(posedge src_clk or negedge rst_n) begin
        if (!rst_n) src_q <= 1'b0;
        else        src_q <= d_in;
    end

    logic a1, a2, b1, b2, pick_q, out_q;
    logic a1b, b1b;
    buf (a1b, a1);
    buf (b1b, b1);
    always_ff @(posedge dst_clk or negedge rst_n) begin
        if (!rst_n) begin
            a1 <= 1'b0;
            a2 <= 1'b0;
            b1 <= 1'b0;
            b2 <= 1'b0;
            pick_q <= 1'b0;
            out_q <= 1'b0;
        end else begin
            a1 <= src_q;
            a2 <= a1b;
            b1 <= src_q;
            b2 <= b1b;
            pick_q <= pick;
            out_q <= pick_q ? b2 : a2;
        end
    end

    assign q_out = out_q;
endmodule
