// Instruction RAM, boot ROM and data RAM behind the core's two ports.
//
// All are reachable from the data port. The instruction RAM and the boot ROM
// share a single port, so a data access to either takes priority and the fetch
// is not granted. Stores to the ROM fault.
module memory (
    input logic clk_i,
    input logic rst_ni,

    input  logic        imem_req_i,
    input  logic [31:0] imem_addr_i,
    output logic        imem_gnt_o,
    output logic [31:0] imem_rdata_o,
    output logic        imem_err_o,

    input  logic        dmem_req_i,
    input  logic        dmem_we_i,
    input  logic [ 3:0] dmem_be_i,
    input  logic [31:0] dmem_addr_i,
    input  logic [31:0] dmem_wdata_i,
    output logic        dmem_err_o,
    output logic        dmem_mmio_o,
    output logic [31:0] dmem_rdata_o
);

  localparam int unsigned WORDS = 16384;  // 64 KiB each

  logic fetch_ok, d_sel_imem, d_sel_dmem, d_sel_rom, d_use_imem;
  assign fetch_ok   = imem_addr_i[31:16] == 16'h0000 || imem_addr_i[31:12] == 20'h0001_0;
  assign d_sel_imem = dmem_addr_i[31:16] == 16'h0000;
  assign d_sel_dmem = dmem_addr_i[31:16] == 16'h1000;
  assign d_sel_rom  = dmem_addr_i[31:12] == 20'h0001_0;
  assign dmem_mmio_o = dmem_addr_i[31:16] == 16'h0200 || dmem_addr_i[31:13] == 19'(32'h2000_0000 >> 13);
  assign dmem_err_o = !d_sel_imem && !d_sel_dmem && !dmem_mmio_o && !(d_sel_rom && !dmem_we_i);
  // The core requests every aligned access without looking at dmem_err_o or
  // dmem_mmio_o, so a request must do nothing here when either is set.
  assign d_use_imem = dmem_req_i && (d_sel_imem || (d_sel_rom && !dmem_we_i));
  assign imem_gnt_o = !d_use_imem;

  // One access per cycle to the instruction side; address bit 16 picks the ROM.
  logic i_req, i_sel_rom;
  logic [15:2] i_addr;
  assign i_req     = d_use_imem || imem_req_i;
  assign i_addr    = d_use_imem ? dmem_addr_i[15:2] : imem_addr_i[15:2];
  assign i_sel_rom = d_use_imem ? dmem_addr_i[16] : imem_addr_i[16];

  logic [31:0] iram_rdata, rom_rdata, d_rdata;

  sram_wrap #(
      .WORDS(WORDS)
  ) u_imem (
      .clk_i,
      .req_i  (i_req && !i_sel_rom),
      .we_i   (d_use_imem && dmem_we_i),
      .be_i   (dmem_be_i),
      .addr_i (i_addr),
      .wdata_i(dmem_wdata_i),
      .rdata_o(iram_rdata)
  );

  boot_rom u_rom (
      .clk_i,
      .rst_ni,
      .req_i  (i_req && i_sel_rom),
      .addr_i (i_addr[11:2]),
      .rdata_o(rom_rdata)
  );

  sram_wrap #(
      .WORDS(WORDS)
  ) u_dmem (
      .clk_i,
      .req_i  (dmem_req_i && d_sel_dmem),
      .we_i   (dmem_we_i),
      .be_i   (dmem_be_i),
      .addr_i (dmem_addr_i[15:2]),
      .wdata_i(dmem_wdata_i),
      .rdata_o(d_rdata)
  );

  // Which memory the read data belongs to, and whether the last fetch was legal.
  logic dsel_iram_q, dsel_rom_q, dsel_dram_q, rsel_rom_q, fetch_err_q;
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      dsel_iram_q <= 1'b0;
      dsel_rom_q  <= 1'b0;
      dsel_dram_q <= 1'b0;
      rsel_rom_q  <= 1'b0;
      fetch_err_q <= 1'b0;
    end else begin
      dsel_iram_q <= dmem_req_i && d_sel_imem;
      dsel_rom_q  <= dmem_req_i && d_sel_rom;
      dsel_dram_q <= dmem_req_i && d_sel_dmem;
      if (i_req) rsel_rom_q <= i_sel_rom;
      if (imem_req_i && imem_gnt_o) fetch_err_q <= !fetch_ok;
    end
  end

  assign imem_rdata_o = rsel_rom_q ? rom_rdata : iram_rdata;
  assign imem_err_o   = fetch_err_q;
  assign dmem_rdata_o = ({32{dsel_iram_q}} & iram_rdata) | ({32{dsel_rom_q}} & rom_rdata) |
                        ({32{dsel_dram_q}} & d_rdata);

  logic unused;
  assign unused = &{imem_addr_i[1:0], dmem_addr_i[1:0]};

endmodule
