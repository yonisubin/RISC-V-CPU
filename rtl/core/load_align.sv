// Picks the addressed byte or half out of a memory word and extends it.
module load_align (
    input  logic [ 2:0] funct3_i,  // [1:0] size, [2] unsigned
    input  logic [ 1:0] offset_i,  // address bits [1:0]
    input  logic [31:0] data_i,
    output logic [31:0] data_o
);

  logic [15:0] half;
  logic [ 7:0] byte_;
  logic        sign;
  assign half  = offset_i[1] ? data_i[31:16] : data_i[15:0];
  assign byte_ = offset_i[0] ? half[15:8] : half[7:0];
  assign sign  = !funct3_i[2] && (funct3_i[0] ? half[15] : byte_[7]);

  always_comb begin
    unique case (funct3_i[1:0])
      2'd0:    data_o = {{24{sign}}, byte_};
      2'd1:    data_o = {{16{sign}}, half};
      default: data_o = data_i;
    endcase
  end

endmodule
