// tb/sim/tb_top.sv plus a register that raises the machine external interrupt,
// which the certification tests need and no peripheral can do by itself. It is a
// word at 0x3000_0004, laid out like Sail's "simple interrupt generator": bit 11
// selects the external interrupt, bit 31 is its new value.
module tb_top
  import rv_pkg::*;
(
    input  logic        clk_i,
    input  logic        rst_ni,
    output logic        retire_o,
    output logic [31:0] retire_pc_o,
    output logic [31:0] retire_instr_o,
    output logic        retire_rd_we_o,
    output logic [31:0] retire_rd_data_o,
    output logic        retire_mem_req_o,
    output logic        retire_mem_we_o,
    output logic [ 3:0] retire_mem_be_o,
    output logic [31:0] retire_mem_addr_o,
    output logic [31:0] retire_mem_wdata_o,
    output logic        trap_o,
    output logic        trap_irq_o,
    output logic [ 3:0] trap_cause_o,
    input  logic        mmio_wait_i,  // hold off a peripheral access
    input  logic [ 2:0] irq_i         // external, timer, software; besides the real ones
);

  logic ireq, ignt, ierr, dreq, dwe, derr;
  logic [31:0] iaddr, irdata, daddr, dwdata, drdata;
  logic    [3:0] dbe;
  retire_t       retire;

  logic dmmio, mvalid, mwe, mready, irq_software, irq_timer, irq_external;
  logic [31:0] maddr, mwdata, mrdata;
  logic [ 3:0] mbe;
  logic [63:0] mtime;

  logic mem_mmio, mem_err, sel_irq, irq_test_q;
  assign sel_irq = daddr == 32'h3000_0004;
  assign dmmio   = mem_mmio || sel_irq;
  assign derr    = mem_err && !sel_irq;
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) irq_test_q <= 1'b0;
    else if (mvalid && mready && !mmio_wait_i && mwe && maddr == 32'h3000_0004 && mwdata[11])
      irq_test_q <= mwdata[31];
  end

  core u_core (
      .clk_i,
      .rst_ni,
      .imem_req_o  (ireq),
      .imem_addr_o (iaddr),
      .imem_gnt_i  (ignt),
      .imem_rdata_i(irdata),
      .imem_err_i  (ierr),
      .dmem_req_o  (dreq),
      .dmem_we_o   (dwe),
      .dmem_be_o   (dbe),
      .dmem_addr_o (daddr),
      .dmem_wdata_o(dwdata),
      .dmem_err_i  (derr),
      .dmem_mmio_i (dmmio),
      .dmem_rdata_i(drdata),
      .mmio_valid_o(mvalid),
      .mmio_we_o   (mwe),
      .mmio_be_o   (mbe),
      .mmio_addr_o (maddr),
      .mmio_wdata_o(mwdata),
      .mmio_rdata_i(mrdata),
      .mmio_ready_i(mready && !mmio_wait_i),
      .irq_software_i(irq_software || irq_i[0]),
      .irq_timer_i   (irq_timer || irq_i[1]),
      .irq_external_i(irq_external || irq_test_q || irq_i[2]),
      .mtime_i     (mtime),
      .retire_o    (retire)
  );

  /* verilator lint_off PINCONNECTEMPTY */
  periph u_periph (
      .clk_i,
      .rst_ni,
      .mmio_valid_i  (mvalid && !mmio_wait_i),
      .mmio_we_i     (mwe),
      .mmio_addr_i   (maddr),
      .mmio_wdata_i  (mwdata),
      .mmio_rdata_o  (mrdata),
      .mmio_ready_o  (mready),
      .irq_software_o(irq_software),
      .irq_timer_o   (irq_timer),
      .irq_external_o(irq_external),
      .mtime_o       (mtime),
      .uart_rx_i     (1'b1),
      .uart_tx_o     (),
      .gpio_i        ('0),
      .gpio_o        (),
      .gpio_oe_o     ()
  );
  /* verilator lint_on PINCONNECTEMPTY */

  memory u_mem (
      .clk_i,
      .rst_ni,
      .imem_req_i  (ireq),
      .imem_addr_i (iaddr),
      .imem_gnt_o  (ignt),
      .imem_rdata_o(irdata),
      .imem_err_o  (ierr),
      .dmem_req_i  (dreq),
      .dmem_we_i   (dwe),
      .dmem_be_i   (dbe),
      .dmem_addr_i (daddr),
      .dmem_wdata_i(dwdata),
      .dmem_err_o  (mem_err),
      .dmem_mmio_o (mem_mmio),
      .dmem_rdata_o(drdata)
  );

  assign retire_o           = retire.valid;
  assign retire_pc_o        = retire.pc;
  assign retire_instr_o     = retire.instr;
  assign retire_rd_we_o     = retire.rd_we;
  assign retire_rd_data_o   = retire.rd_data;
  assign retire_mem_req_o   = retire.mem.req;
  assign retire_mem_we_o    = retire.mem.we && retire.valid;
  assign retire_mem_be_o    = retire.mem.be;
  assign retire_mem_addr_o  = retire.mem.addr;
  assign retire_mem_wdata_o = retire.mem.wdata;
  assign trap_o             = retire.trap;
  assign trap_irq_o         = retire.irq;
  assign trap_cause_o       = retire.cause;

  // For formal and for the bus only.
  logic unused;
  assign unused = &{mbe, retire.rs1, retire.rs2, retire.next_pc, retire.mem.rdata};

endmodule
