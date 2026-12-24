// Behavioural and macro versions of sram_wrap side by side, same inputs. The
// test build renames the behavioural module, as both are called sram_wrap.
module sram_compare_tb (
    input  logic        clk_i,
    input  logic        req_i,
    input  logic        we_i,
    input  logic [ 3:0] be_i,
    input  logic [13:0] addr_i,
    input  logic [31:0] wdata_i,
    output logic [31:0] rdata_model_o,
    output logic [31:0] rdata_macro_o
);
  sram_wrap_model u_model (.*, .rdata_o(rdata_model_o));
  sram_wrap u_macro (.*, .rdata_o(rdata_macro_o));
endmodule
