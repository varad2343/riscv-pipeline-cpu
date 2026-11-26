// Runs one program, then dumps registers and data memory for comparison with the reference model.
`timescale 1ns/1ps
module tb_cpu;
    reg clk = 0, rst = 1;
    wire [31:0] imem_addr, dmem_addr, dmem_wdata;
    wire [3:0]  dmem_we;
    wire        halted;
    reg [31:0] imem [0:1023];
    reg [31:0] dmem [0:1023];
    integer i, fd, cycles = 0;

    cpu dut (.clk(clk), .rst(rst), .imem_addr(imem_addr), .imem_data(imem[imem_addr[11:2]]),
             .dmem_addr(dmem_addr), .dmem_wdata(dmem_wdata), .dmem_we(dmem_we),
             .dmem_rdata(dmem[dmem_addr[11:2]]), .halted(halted));

    always #5 clk = ~clk;

    always @(posedge clk) begin
        if (dmem_we[0]) dmem[dmem_addr[11:2]][7:0]   <= dmem_wdata[7:0];
        if (dmem_we[1]) dmem[dmem_addr[11:2]][15:8]  <= dmem_wdata[15:8];
        if (dmem_we[2]) dmem[dmem_addr[11:2]][23:16] <= dmem_wdata[23:16];
        if (dmem_we[3]) dmem[dmem_addr[11:2]][31:24] <= dmem_wdata[31:24];
    end

    initial begin
        for (i = 0; i < 1024; i = i + 1) begin imem[i] = 32'h00100073; dmem[i] = 0; end
        $readmemh("prog.hex", imem);
        repeat (3) @(negedge clk);
        rst = 0;
        while (!halted && cycles < 100000) begin @(posedge clk); cycles = cycles + 1; end
        repeat (4) @(posedge clk);
        fd = $fopen("state.txt", "w");
        for (i = 0; i < 32; i = i + 1)   $fdisplay(fd, "%h", dut.regs[i]);
        for (i = 0; i < 1024; i = i + 1) $fdisplay(fd, "%h", dmem[i]);
        $fclose(fd);
        if (halted) $display("HALTED %0d", cycles);
        else $display("TIMEOUT");
        $finish;
    end
endmodule
