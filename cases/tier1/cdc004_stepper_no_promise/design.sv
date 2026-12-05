// Mutant of fx_cdc004_good_marked_gray with its promise removed:
// src_q still flips one bit per clock, but no structural check can see
// that, and a single-stage bus clears CDC-004 only on a structural
// proof or a promise. With neither, CDC-004 fires at dst_q.
module cdc004_stepper_no_promise (
    input  logic ca,
    input  logic cb,
    input  logic rst,
    output logic [3:0] q
);
  logic [3:0] src_q;
  logic [3:0] dst_q;
  // Reflected one-bit-per-clock increment: on even parity flip bit 0,
  // otherwise flip the bit above the lowest set bit.
  always_ff @(posedge ca)
    if (rst) src_q <= 4'h0;
    else if (~^src_q) src_q[0] <= ~src_q[0];
    else if (src_q[0]) src_q[1] <= ~src_q[1];
    else if (src_q[1]) src_q[2] <= ~src_q[2];
    else src_q[3] <= ~src_q[3];
  always_ff @(posedge cb) dst_q <= src_q;
  assign q = dst_q;
endmodule
