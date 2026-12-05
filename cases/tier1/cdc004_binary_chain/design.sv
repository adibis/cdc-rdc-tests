// Mutant of cdc004_gray_chain_silent: the binary counter crosses as is,
// with no gray encoding. 01 -> 10 moves both lanes at once, and the
// 2-deep multi-bit chain cannot make lanes that settle on different
// cycles agree: CDC-004 at the chain head s1.
module cdc004_binary_chain (
    input  logic ca,
    input  logic cb,
    input  logic rst,
    output logic [1:0] q
);
    logic [1:0] bin;
    logic [1:0] breg;
    logic [1:0] s1;
    always_ff @(posedge ca) bin <= rst ? 2'd0 : bin + 2'd1;
    always_ff @(posedge ca) breg <= rst ? 2'd0 : bin;
    always_ff @(posedge cb) s1 <= breg;
    always_ff @(posedge cb) q <= s1;
endmodule
