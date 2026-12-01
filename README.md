# RV32I 5-Stage Pipelined CPU

![riscv-pipeline-cpu technical overview](docs/figure.jpg)

A RISC-V processor in Verilog-2001 with a Python assembler and reference simulator for verification.

## Pipeline
`IF -> ID -> EX -> MEM -> WB`

| Hazard | Handling |
|---|---|
| Data dependency | Forwarding from EX/MEM and MEM/WB, write-through register file |
| Load-use | One-cycle stall |
| Taken branch / jump | Resolved in EX, two instructions flushed |

Supports the RV32I integer instructions: arithmetic, logic, shifts, byte/half/word loads and stores, branches, `JAL`, `JALR`, `LUI`, `AUIPC`. `EBREAK` halts the core.

## Verification
`run.py` executes each program on both the RTL and the Python model, then compares all 32 registers and 4 KB of data memory:
- 5 directed hazard tests
- a bubble-sort program (1,118 instructions, CPI 1.51)
- 200 random, hazard-heavy programs
- hand-checked encodings that anchor the assembler

57,000+ instructions compared. Removing the load-use stall, a forwarding path, the branch flush or the store block after halt makes the tests fail.

## Run
Needs Icarus Verilog and Python.
```bash
python run.py
```

## Not included
CSRs, traps, interrupts, `FENCE` semantics, misaligned accesses, caches. Memories read combinationally. This is not an official RISC-V compliance run, and the design has not been synthesized.
