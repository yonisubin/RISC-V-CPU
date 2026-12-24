// UART, 8N1, with a 16-byte receive FIFO.
//
//   0x0  DATA    write: send a byte (ignored unless TX_READY)
//                read: take the oldest received byte, 0 if there is none
//   0x4  STATUS  [0] RX_VALID   a received byte is waiting
//                [1] TX_READY   transmitter idle
//                [2] OVERRUN    a byte arrived with the FIFO full and was lost
//                [3] FRAME_ERR  a byte without a stop bit was dropped
//                OVERRUN and FRAME_ERR stay set until written with 1
//   0x8  DIV     clock cycles per bit, 16 bits, at least 8
//   0xC  CTRL    [0] RX_IRQ_EN  interrupt while RX_VALID
module uart #(
    parameter logic [15:0] DIV_RESET = 16'd434  // 115200 baud at 50 MHz
) (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic        re_i,     // reads have side effects
    input  logic        we_i,
    input  logic [ 3:0] addr_i,
    input  logic [31:0] wdata_i,
    output logic [31:0] rdata_o,
    output logic        irq_o,
    input  logic        rx_i,
    output logic        tx_o
);

  typedef enum logic [2:0] {
    RX_IDLE,
    RX_START,
    RX_DATA,
    RX_STOP,
    RX_BREAK
  } rx_state_e;

  logic [15:0] div_q;
  logic irq_en_q, overrun_q, frame_err_q;
  logic wr_data, wr_status, rd_data;
  assign wr_data   = we_i && addr_i == 4'h0;
  assign wr_status = we_i && addr_i == 4'h4;
  assign rd_data   = re_i && addr_i == 4'h0;

  // ---------------------------------------------------------------- transmit

  logic [9:0] tx_shift_q;  // stop, data, start
  logic [3:0] tx_bits_q;
  logic [15:0] tx_cnt_q;
  logic tx_ready;

  assign tx_ready = tx_bits_q == '0;
  assign tx_o     = tx_shift_q[0];

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      tx_shift_q <= '1;
      tx_bits_q  <= '0;
      tx_cnt_q   <= '0;
    end else if (tx_ready) begin
      if (wr_data) begin
        tx_shift_q <= {1'b1, wdata_i[7:0], 1'b0};
        tx_bits_q  <= 4'd10;
        tx_cnt_q   <= div_q - 16'd1;
      end
    end else if (tx_cnt_q == '0) begin
      tx_shift_q <= {1'b1, tx_shift_q[9:1]};
      tx_bits_q  <= tx_bits_q - 4'd1;
      tx_cnt_q   <= div_q - 16'd1;
    end else begin
      tx_cnt_q <= tx_cnt_q - 16'd1;
    end
  end

  // ----------------------------------------------------------------- receive

  logic [1:0] rx_sync_q;
  logic rx, sample, push, frame_err;
  rx_state_e rx_state_q;
  logic [ 7:0] rx_shift_q;
  logic [ 2:0] rx_bit_q;
  logic [15:0] rx_cnt_q;

  assign rx        = rx_sync_q[1];
  assign sample    = rx_cnt_q == '0;
  assign push      = rx_state_q == RX_STOP && sample && rx;
  assign frame_err = rx_state_q == RX_STOP && sample && !rx;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      rx_sync_q  <= '1;
      rx_state_q <= RX_IDLE;
      rx_shift_q <= '0;
      rx_bit_q   <= '0;
      rx_cnt_q   <= '0;
    end else begin
      rx_sync_q <= {rx_sync_q[0], rx_i};
      rx_cnt_q  <= sample ? div_q - 16'd1 : rx_cnt_q - 16'd1;
      unique case (rx_state_q)
        RX_IDLE: begin
          rx_cnt_q <= {1'b0, div_q[15:1]} - 16'd1;  // to the middle of the start bit
          rx_bit_q <= '0;
          if (!rx) rx_state_q <= RX_START;
        end
        RX_START: if (sample) rx_state_q <= rx ? RX_IDLE : RX_DATA;
        RX_DATA:
        if (sample) begin
          rx_shift_q <= {rx, rx_shift_q[7:1]};
          rx_bit_q   <= rx_bit_q + 3'd1;
          if (rx_bit_q == 3'd7) rx_state_q <= RX_STOP;
        end
        RX_STOP: if (sample) rx_state_q <= rx ? RX_IDLE : RX_BREAK;
        default: if (rx) rx_state_q <= RX_IDLE;  // RX_BREAK: wait for an idle line
      endcase
    end
  end

  // FIFO; the extra pointer bit tells full from empty.
  logic [7:0] fifo_q[16];
  logic [4:0] wptr_q, rptr_q;
  logic empty, full;
  assign empty = wptr_q == rptr_q;
  assign full  = wptr_q == {~rptr_q[4], rptr_q[3:0]};

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      for (int i = 0; i < 16; i++) fifo_q[i] <= '0;
      wptr_q <= '0;
      rptr_q <= '0;
    end else begin
      if (push && !full) begin
        fifo_q[wptr_q[3:0]] <= rx_shift_q;
        wptr_q              <= wptr_q + 5'd1;
      end
      if (rd_data && !empty) rptr_q <= rptr_q + 5'd1;
    end
  end

  // --------------------------------------------------------------- registers

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      div_q       <= DIV_RESET;
      irq_en_q    <= 1'b0;
      overrun_q   <= 1'b0;
      frame_err_q <= 1'b0;
    end else begin
      if (we_i && addr_i == 4'h8) div_q <= wdata_i[15:0];
      if (we_i && addr_i == 4'hC) irq_en_q <= wdata_i[0];
      overrun_q   <= (push && full) || (overrun_q && !(wr_status && wdata_i[2]));
      frame_err_q <= frame_err || (frame_err_q && !(wr_status && wdata_i[3]));
    end
  end

  always_comb begin
    unique case (addr_i)
      4'h0:    rdata_o = empty ? '0 : {24'b0, fifo_q[rptr_q[3:0]]};
      4'h4:    rdata_o = {28'b0, frame_err_q, overrun_q, tx_ready, !empty};
      4'h8:    rdata_o = {16'b0, div_q};
      4'hC:    rdata_o = {31'b0, irq_en_q};
      default: rdata_o = '0;
    endcase
  end

  assign irq_o = irq_en_q && !empty;

  logic unused;
  assign unused = &{wdata_i[31:16]};

endmodule
