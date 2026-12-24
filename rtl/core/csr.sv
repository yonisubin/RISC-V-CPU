// Machine-mode CSRs, trap state and interrupt selection.
//
// A CSR instruction must see every older instruction already counted in
// minstret, and raise commit_i in the same cycle as its own retire_i. It then
// reads minstret without itself, and a write to minstret is not incremented.
module csr (
    input logic clk_i,
    input logic rst_ni,

    // CSR instruction
    input  logic [11:0] addr_i,
    input  logic [ 1:0] op_i,      // funct3[1:0]: 01 write, 10 set, 11 clear
    input  logic [31:0] wdata_i,   // rs1 or zero-extended immediate
    input  logic        we_i,      // instruction writes the CSR
    input  logic        commit_i,  // perform the write at this clock edge
    output logic [31:0] rdata_o,
    output logic        illegal_o,

    // Traps; trap_i outranks mret_i and commit_i
    input  logic        trap_i,
    input  logic [31:0] trap_pc_i,
    input  logic [31:0] trap_cause_i,
    input  logic [31:0] trap_tval_i,
    input  logic        mret_i,
    output logic [31:0] trap_vector_o,
    output logic [31:0] mepc_o,

    input logic        retire_i,
    input logic [63:0] mtime_i,

    // Interrupts
    input  logic        irq_software_i,
    input  logic        irq_timer_i,
    input  logic        irq_external_i,
    output logic        irq_pending_o,   // enabled, pending and mstatus.MIE set
    output logic [31:0] irq_cause_o,     // valid with irq_pending_o
    output logic        wfi_wake_o       // enabled and pending
);

  localparam logic [11:0] MSTATUS = 12'h300;
  localparam logic [11:0] MISA = 12'h301;
  localparam logic [11:0] MIE = 12'h304;
  localparam logic [11:0] MTVEC = 12'h305;
  localparam logic [11:0] MSTATUSH = 12'h310;
  localparam logic [11:0] MCOUNTINHIBIT = 12'h320;
  localparam logic [11:0] MSCRATCH = 12'h340;
  localparam logic [11:0] MEPC = 12'h341;
  localparam logic [11:0] MCAUSE = 12'h342;
  localparam logic [11:0] MTVAL = 12'h343;
  localparam logic [11:0] MIP = 12'h344;
  localparam logic [11:0] MCYCLE = 12'hB00;
  localparam logic [11:0] MINSTRET = 12'hB02;
  localparam logic [11:0] MCYCLEH = 12'hB80;
  localparam logic [11:0] MINSTRETH = 12'hB82;
  localparam logic [11:0] CYCLE = 12'hC00;
  localparam logic [11:0] TIME = 12'hC01;
  localparam logic [11:0] INSTRET = 12'hC02;
  localparam logic [11:0] CYCLEH = 12'hC80;
  localparam logic [11:0] TIMEH = 12'hC81;
  localparam logic [11:0] INSTRETH = 12'hC82;
  localparam logic [11:0] MVENDORID = 12'hF11;
  localparam logic [11:0] MARCHID = 12'hF12;
  localparam logic [11:0] MIMPID = 12'hF13;
  localparam logic [11:0] MHARTID = 12'hF14;
  localparam logic [11:0] MCONFIGPTR = 12'hF15;

  localparam logic [31:0] MISA_RV32IM = 32'h4000_1100;

  logic mstatus_mie, mstatus_mpie;
  logic ie_software, ie_timer, ie_external;
  logic [31:2] mtvec_base, mepc;
  logic mtvec_vectored;
  logic [31:0] mscratch, mcause, mtval;
  logic [63:0] mcycle, minstret;

  // mhpmcounter3-31 (+h) and mhpmevent3-31
  logic hpm;
  assign hpm = ((addr_i[11:8] == 4'hB && addr_i[6:5] == 2'b00) || addr_i[11:5] == 7'b0011_001) &&
               addr_i[4:0] >= 5'd3;

  logic [31:0] mip;
  assign mip = {20'b0, irq_external_i, 3'b0, irq_timer_i, 3'b0, irq_software_i, 3'b0};

  // Read
  logic known;
  always_comb begin
    known   = 1'b1;
    rdata_o = '0;
    unique case (addr_i)
      MSTATUS:              rdata_o = {19'b0, 2'b11, 3'b0, mstatus_mpie, 3'b0, mstatus_mie, 3'b0};
      MISA:                 rdata_o = MISA_RV32IM;
      MIE:                  rdata_o = {20'b0, ie_external, 3'b0, ie_timer, 3'b0, ie_software, 3'b0};
      MTVEC:                rdata_o = {mtvec_base, 1'b0, mtvec_vectored};
      MSCRATCH:             rdata_o = mscratch;
      MEPC:                 rdata_o = mepc_o;
      MCAUSE:               rdata_o = mcause;
      MTVAL:                rdata_o = mtval;
      MIP:                  rdata_o = mip;
      MCYCLE, CYCLE:        rdata_o = mcycle[31:0];
      MCYCLEH, CYCLEH:      rdata_o = mcycle[63:32];
      MINSTRET, INSTRET:    rdata_o = minstret[31:0];
      MINSTRETH, INSTRETH:  rdata_o = minstret[63:32];
      TIME:                 rdata_o = mtime_i[31:0];
      TIMEH:                rdata_o = mtime_i[63:32];
      MSTATUSH, MCOUNTINHIBIT, MVENDORID, MARCHID, MIMPID, MHARTID, MCONFIGPTR: ;
      default:              known = hpm;
    endcase
  end

  // Addresses with the top two bits set are read-only.
  assign illegal_o = !known || (we_i && addr_i[11:10] == 2'b11);

  // Write
  logic write;
  logic [31:0] wdata;
  assign write = commit_i && we_i && !illegal_o && !trap_i;
  always_comb begin
    unique case (op_i)
      2'b10:   wdata = rdata_o | wdata_i;
      2'b11:   wdata = rdata_o & ~wdata_i;
      default: wdata = wdata_i;
    endcase
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      mstatus_mie    <= 1'b0;
      mstatus_mpie   <= 1'b0;
      ie_software    <= 1'b0;
      ie_timer       <= 1'b0;
      ie_external    <= 1'b0;
      mtvec_base     <= '0;
      mtvec_vectored <= 1'b0;
      mscratch       <= '0;
      mepc           <= '0;
      mcause         <= '0;
      mtval          <= '0;
    end else if (trap_i) begin
      mstatus_mpie <= mstatus_mie;
      mstatus_mie  <= 1'b0;
      mepc         <= trap_pc_i[31:2];
      mcause       <= trap_cause_i;
      mtval        <= trap_tval_i;
    end else if (mret_i) begin
      mstatus_mie  <= mstatus_mpie;
      mstatus_mpie <= 1'b1;
    end else if (write) begin
      case (addr_i)
        MSTATUS: begin
          mstatus_mie  <= wdata[3];
          mstatus_mpie <= wdata[7];
        end
        MIE: begin
          ie_software <= wdata[3];
          ie_timer    <= wdata[7];
          ie_external <= wdata[11];
        end
        MTVEC: begin
          mtvec_base     <= wdata[31:2];
          mtvec_vectored <= wdata[0];
        end
        MSCRATCH: mscratch <= wdata;
        MEPC:     mepc <= wdata[31:2];
        MCAUSE:   mcause <= wdata;
        MTVAL:    mtval <= wdata;
        default:  ;
      endcase
    end
  end

  // Counters. A write to either half replaces the increment of all 64 bits.
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      mcycle   <= '0;
      minstret <= '0;
    end else begin
      if (write && addr_i == MCYCLE) mcycle[31:0] <= wdata;
      else if (write && addr_i == MCYCLEH) mcycle[63:32] <= wdata;
      else mcycle <= mcycle + 64'd1;

      if (write && addr_i == MINSTRET) minstret[31:0] <= wdata;
      else if (write && addr_i == MINSTRETH) minstret[63:32] <= wdata;
      else if (retire_i) minstret <= minstret + 64'd1;
    end
  end

  // Interrupt causes fit in four bits.
  assign mepc_o = {mepc, 2'b00};
  assign trap_vector_o[1:0] = 2'b00;
  assign trap_vector_o[31:2] =
      mtvec_base + ((mtvec_vectored && trap_cause_i[31]) ? 30'(trap_cause_i[3:0]) : 30'd0);

  // Priority: external, software, timer.
  logic software, timer, external;
  assign software      = irq_software_i && ie_software;
  assign timer         = irq_timer_i && ie_timer;
  assign external      = irq_external_i && ie_external;
  assign wfi_wake_o    = software || timer || external;
  assign irq_pending_o = wfi_wake_o && mstatus_mie;
  assign irq_cause_o   = {1'b1, 27'b0, external ? 4'd11 : software ? 4'd3 : 4'd7};

  logic unused;
  assign unused = ^trap_pc_i[1:0];

endmodule
