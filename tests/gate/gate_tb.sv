// Runs a gate-level netlist of the SoC (or of the chip, with +define+CHIP).
//
//   +script=FILE   what the host does on the serial line, see run.py
//   +ram=FILE      "address word" pairs, preloaded over the random contents
//   +tohost=ADDR   stop when this word becomes non-zero; 1 is a pass
//   +seed=N        random RAM contents
//   +timeout=N     clock cycles
//
// Before reset the flip-flops hold X (Icarus Verilog) or random values
// (Verilator), and the clock runs in that state.
`timescale 1ns / 10ps
module gate_tb;

  logic clk = 0, rst_n = 1, rx = 1;
  wire tx;
  wire [15:0] gpio_out, gpio_oe;
  always #10 clk = !clk;

  // +no_reset plants a fault: the chip never sees its reset.
  logic no_reset = 0;
  wire rst_pin = rst_n || no_reset;

`ifdef CHIP
  // Pads are inout ports. They must connect to nets: Verilator silently drops
  // later changes of a variable connected to one.
  wire clk_pad = clk, rst_n_pad = rst_pin, uart_rx_pad = rx;
  wire [15:0] gpio_pad;
  wire vdd = 1'b1, vss = 1'b0;
  chip dut (
`ifdef USE_POWER_PINS
      .IOVDD(vdd), .IOVSS(vss), .VDD(vdd), .VSS(vss),
`endif
      .clk_pad(clk_pad), .rst_n_pad(rst_n_pad), .uart_rx_pad(uart_rx_pad), .uart_tx_pad(tx), .gpio_pad(gpio_pad)
  );
  assign gpio_out = gpio_pad;
  assign gpio_oe  = '0;
  // The inputs as the chip sees them, behind the pad cells
  wire in_clk = dut.u_pad_clk.p2c, in_rst_n = dut.u_pad_rst_n.p2c, in_rx = dut.u_pad_uart_rx.p2c;
`else
  soc dut (
      .clk_i(clk), .rst_ni(rst_pin), .uart_rx_i(rx), .uart_tx_o(tx),
      .gpio_i(16'h0), .gpio_o(gpio_out), .gpio_oe_o(gpio_oe)
  );
  wire in_clk = dut.clk_i, in_rst_n = dut.rst_ni, in_rx = dut.uart_rx_i;
`endif

  // Access to RAMs and flip-flops, made by run.py for this netlist
  `include "ram_access.svh"

  integer cycles = 0;
  always @(posedge clk) cycles = cycles + 1;

  // Every edge the testbench drives must arrive inside the chip.
  integer clk_in = 0, rst_falls = 0, rst_rises = 0, rx_in = 0, rx_out = 0;
  always @(posedge in_clk) clk_in = clk_in + 1;
  always @(negedge in_rst_n) if (cycles > 0) rst_falls = rst_falls + 1;
  always @(posedge in_rst_n) if (cycles > 0) rst_rises = rst_rises + 1;
  always @(in_rx) if (cycles > 0) rx_in = rx_in + 1;
  always @(rx) if (cycles > 0) rx_out = rx_out + 1;

  // Only the first verdict counts: other processes may still run in this step.
  logic done = 0;
  task fail(input string why);
    if (!done) $display("FAIL: %0s (cycle %0d)", why, cycles);
    done = 1;
    $finish;
  endtask

  // -------------------------------------------------------------- host's side

  integer bit_time = 434;
  logic [7:0] rx_fifo[1024];
  integer rx_w = 0, rx_r = 0, k;
  logic [7:0] rx_byte;
  logic live = 0;

  initial begin
    @(posedge live);
    forever begin
      @(negedge clk);
      if (tx === 1'b0) begin
        repeat (bit_time / 2) @(negedge clk);
        if (tx !== 1'b0) fail("bad start bit");
        for (k = 0; k < 8; k = k + 1) begin
          repeat (bit_time) @(negedge clk);
          rx_byte[k] = tx;
        end
        repeat (bit_time) @(negedge clk);
        if (tx !== 1'b1) fail("bad stop bit");
        rx_fifo[rx_w%1024] = rx_byte;
        rx_w = rx_w + 1;
      end
    end
  end

  // From the start of reset on, X or a floating pad (Z) is an error. Verilator
  // reads a floating pad as 0, which fails where the line should be idle.
  logic watch = 0;
  always @(negedge clk) if (watch && tx !== 1'b0 && tx !== 1'b1) fail("serial output unknown or floating");
  always @(negedge clk) if (live && ram_request_unknown(0)) fail("RAM request unknown");

  integer fd, code, i, seed, timeout, op, status;
  logic [31:0] addr, data, tohost;
  string script, ram;

  always @(negedge clk) if (live && cycles > timeout) fail("timeout");

  task send(input logic [7:0] value);
    logic [9:0] frame;
    frame = {1'b1, value, 1'b0};
    for (int b = 0; b < 10; b = b + 1) begin
      rx = frame[b];
      repeat (bit_time) @(negedge clk);
    end
  endtask

  initial begin
    if (!$value$plusargs("script=%s", script)) script = "";
    if (!$value$plusargs("ram=%s", ram)) ram = "";
    if (!$value$plusargs("tohost=%h", tohost)) tohost = '0;
    if (!$value$plusargs("seed=%d", seed)) seed = 1;
    if (!$value$plusargs("timeout=%d", timeout)) timeout = 1000000;

    repeat (20) @(negedge clk);
    no_reset = $test$plusargs("no_reset") != 0;
    $display("before reset: %0d of %0d flip-flops at 1, %0d at 0", flops_at(1'b1), FLOPS, flops_at(1'b0));
    if ($test$plusargs("probe")) $finish;

    // Reset is asynchronous: it must act before the next clock edge.
    rst_n = 0;
    #5;
    if (in_rst_n !== 1'b0) fail("reset does not reach the chip");
    if (flops_at(1'b0) != FLOPS) begin
      show_unreset;
      fail("flip-flops not cleared by reset");
    end
    if (tx !== 1'b1) fail("serial output not idle in reset");
    watch = 1;
`ifdef CHIP
    if (gpio_out !== 16'hzzzz && gpio_out !== 16'h0000) fail("GPIO pads driven in reset");
`else
    if (gpio_oe !== 16'h0) fail("GPIO enabled in reset");
`endif

    if ($test$plusargs("reset_only")) begin
      if (!done) $display("PASS: reset");
      done = 1;
      $finish;
    end

    for (i = 0; i < 16384; i = i + 1) begin
      ram_write(1'b0, i[13:0], $urandom(seed));
      ram_write(1'b1, i[13:0], $urandom(seed));
    end
    if (ram != "") begin
      fd = $fopen(ram, "r");
      if (fd == 0) fail("no RAM file");
      code = $fscanf(fd, "%h %h", addr, data);
      while (code == 2) begin
        ram_write(addr[28], addr[15:2], data);
        code = $fscanf(fd, "%h %h", addr, data);
      end
      $fclose(fd);
    end
    repeat (3) @(negedge clk);
    #3 rst_n = 1;
    #5 if (in_rst_n !== 1'b1) fail("reset release does not reach the chip");
    @(negedge clk);
    live = 1;

    fd = $fopen(script, "r");
    if (fd == 0) fail("no script");
    code = $fscanf(fd, "%d %h", op, data);
    while (code == 2) begin
      case (op)
        0: send(data[7:0]);
        1: begin
          while (rx_w == rx_r) @(negedge clk);
          if (rx_fifo[rx_r%1024] !== data[7:0]) begin
            $display("received %h, expected %h", rx_fifo[rx_r%1024], data[7:0]);
            fail("wrong byte on the serial line");
          end
          rx_r = rx_r + 1;
        end
        default: bit_time = data;
      endcase
      code = $fscanf(fd, "%d %h", op, data);
    end
    $fclose(fd);

    data = ram_read(tohost[28], tohost[15:2]);
    while (data === 32'h0) begin
      @(negedge clk);
      data = ram_read(tohost[28], tohost[15:2]);
    end
    if (data !== 32'h1) begin
      $display("tohost = %h", data);
      fail("program reported a failure");
    end
    repeat (20 * bit_time) @(negedge clk);
    if (rx_w != rx_r) fail("extra bytes on the serial line");
    if (rst_falls != 1 || rst_rises != 1) fail("reset did not pulse once inside the chip");
    if (clk_in != cycles) fail("clock edges lost");
    if (rx_out == 0 || rx_in != rx_out) fail("serial input edges lost");
    if (!done) $display("PASS: %0d cycles", cycles);
    $finish;
  end

endmodule
