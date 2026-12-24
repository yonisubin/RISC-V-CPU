// Places store data on the byte lanes and checks the alignment of any access.
// size_i is funct3[1:0]: 0 = byte, 1 = half, 2 = word.
module store_align (
    input  logic [ 1:0] size_i,
    input  logic [ 1:0] offset_i,     // address bits [1:0]
    input  logic [31:0] data_i,
    output logic [ 3:0] be_o,
    output logic [31:0] data_o,
    output logic        misaligned_o
);

  always_comb begin
    unique case (size_i)
      2'd0: begin
        be_o         = 4'b0001 << offset_i;
        data_o       = {4{data_i[7:0]}};
        misaligned_o = 1'b0;
      end
      2'd1: begin
        be_o         = offset_i[1] ? 4'b1100 : 4'b0011;
        data_o       = {2{data_i[15:0]}};
        misaligned_o = offset_i[0];
      end
      default: begin
        be_o         = 4'b1111;
        data_o       = data_i;
        misaligned_o = offset_i != 2'd0;
      end
    endcase
  end

endmodule
