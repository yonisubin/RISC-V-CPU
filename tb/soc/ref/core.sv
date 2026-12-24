// The single-cycle reference core behind the pipelined core's ports, so the
// boot test can tell a fault in the SoC from one in the pipeline. An
// instruction takes two cycles, a RAM load three. No CSRs or interrupts.
//
// core_single has no stall input, but a fetch error stops it without changing
// any state, so that is what holds it here.
module core
  import rv_pkg::*;
#(
    parameter logic [31:0] RESET_PC = 32'h0
) (
    input  logic        clk_i,
    input  logic        rst_ni,
    output logic        imem_req_o,
    output logic [31:0] imem_addr_o,
    input  logic        imem_gnt_i,
    input  logic [31:0] imem_rdata_i,
    input  logic        imem_err_i,
    output logic        dmem_req_o,
    output logic        dmem_we_o,
    output logic [ 3:0] dmem_be_o,
    output logic [31:0] dmem_addr_o,
    output logic [31:0] dmem_wdata_o,
    input  logic        dmem_err_i,
    input  logic        dmem_mmio_i,
    input  logic [31:0] dmem_rdata_i,
    output logic        mmio_valid_o,
    output logic        mmio_we_o,
    output logic [ 3:0] mmio_be_o,
    output logic [31:0] mmio_addr_o,
    output logic [31:0] mmio_wdata_o,
    input  logic [31:0] mmio_rdata_i,
    input  logic        mmio_ready_i,
    input  logic        irq_software_i,
    input  logic        irq_timer_i,
    input  logic        irq_external_i,
    input  logic [63:0] mtime_i,
    output retire_t     retire_o
);

  typedef enum logic [1:0] {
    FETCH,
    EXEC,
    LOAD
  } state_e;
  state_e state_q;

  logic first_q, req, we, go, err, rd_we, halted, is_store;
  logic [31:0] ir_q, instr, addr;
  exc_e cause;

  assign instr    = first_q ? imem_rdata_i : ir_q;
  assign is_store = instr[6:0] == 7'b0100011;

  always_comb begin
    unique case (state_q)
      EXEC: go = !req || err || (dmem_mmio_i ? mmio_ready_i : is_store);
      LOAD: go = 1'b1;
      default: go = 1'b0;
    endcase
  end

  core_single #(
      .RESET_PC(RESET_PC)
  ) u_single (
      .clk_i,
      .rst_ni,
      .imem_addr_o,
      .imem_rdata_i    (instr),
      .imem_err_i      (!go),
      .dmem_req_o      (req),
      .dmem_we_o       (we),
      .dmem_be_o,
      .dmem_addr_o     (addr),
      .dmem_wdata_o,
      .dmem_rdata_i    (dmem_mmio_i ? mmio_rdata_i : dmem_rdata_i),
      .dmem_err_i      (err),
      .retire_o        (retire_o.valid),
      .retire_pc_o     (retire_o.pc),
      .retire_instr_o  (retire_o.instr),
      .retire_rd_we_o  (rd_we),
      .retire_rd_data_o(retire_o.rd_data),
      .trap_o          (halted),
      .trap_cause_o    (cause)
  );

  assign err          = dmem_err_i;
  assign imem_req_o   = state_q == FETCH;
  assign dmem_addr_o  = addr;
  assign dmem_we_o    = is_store;
  assign dmem_req_o   = state_q == EXEC && req && !err && !dmem_mmio_i;
  assign mmio_valid_o = state_q == EXEC && req && !err && dmem_mmio_i;
  assign mmio_we_o    = is_store;
  assign mmio_be_o    = dmem_be_o;
  assign mmio_addr_o  = addr;
  assign mmio_wdata_o = dmem_wdata_o;

  // Trace fields that only the pipeline provides
  assign retire_o.trap    = 1'b0;
  assign retire_o.irq     = 1'b0;
  assign retire_o.cause   = '0;
  assign retire_o.rs1     = '0;
  assign retire_o.rs2     = '0;
  assign retire_o.next_pc = '0;
  assign retire_o.rd_we   = rd_we;
  assign retire_o.mem   = '{req: req, we: we, be: dmem_be_o, addr: addr, wdata: dmem_wdata_o, rdata: '0};

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      state_q <= FETCH;
      first_q <= 1'b0;
      ir_q    <= '0;
    end else begin
      ir_q    <= instr;
      first_q <= 1'b0;
      if (state_q == FETCH) begin
        first_q <= imem_gnt_i;
        if (imem_gnt_i) state_q <= EXEC;
      end else if (go) begin
        if (!halted) state_q <= FETCH;
      end else if (dmem_req_o) begin
        state_q <= LOAD;
      end
    end
  end

  logic unused;
  assign unused = &{imem_err_i, irq_software_i, irq_timer_i, irq_external_i, mtime_i, cause};

endmodule
