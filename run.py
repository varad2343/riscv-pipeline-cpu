"""Run directed and random programs on the RTL and compare the final state with the reference model."""
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
sys.path.insert(0, str(ROOT / "tools"))
from rv32 import assemble, simulate, R, I, SHIFT, LOADS, STORES, BRANCHES  # noqa: E402

# Encodings worked out by hand from the RISC-V specification; they anchor the assembler.
KNOWN = {"addi x1, x0, 1": 0x00100093, "add x3, x1, x2": 0x002081B3, "sub x3, x1, x2": 0x402081B3,
         "lw x5, 8(x2)": 0x00812283, "sw x5, 12(x2)": 0x00512623, "beq x1, x2, 8": 0x00208463,
         "jal x1, 16": 0x010000EF, "lui x7, 0x12345": 0x123453B7, "srai x4, x4, 3": 0x40325213,
         "ebreak": 0x00100073}

DIRECTED = {
    "forwarding": """addi x1, x0, 5
        add x2, x1, x1      # EX/MEM to both operands
        add x3, x2, x1      # EX/MEM and MEM/WB together
        add x4, x1, x3
        nop1: addi x5, x0, 7
        addi x6, x0, 0
        add x7, x5, x5      # MEM/WB to both operands
        addi x5, x0, 1
        addi x5, x0, 2
        add x8, x5, x0      # newest value must win
        ebreak""",
    "x0": """addi x0, x0, 99
        add x1, x0, x0
        lui x0, 5
        add x2, x0, x0
        sw x1, 0(x0)
        lw x0, 0(x0)
        add x3, x0, x0
        ebreak""",
    "load_use_and_store_data": """addi x1, x0, -77
        sw x1, 64(x0)       # store data forwarded
        lw x2, 64(x0)
        add x3, x2, x2      # load-use on both operands
        lw x4, 64(x0)
        sw x4, 68(x0)       # load then store of the same register
        lw x5, 68(x0)
        lw x6, 0(x0)
        addi x7, x0, 64
        sw x7, 0(x0)
        lw x8, 0(x0)
        lw x9, 0(x8)        # load-use on an address
        ebreak""",
    "bytes_and_halves": """lui x1, 0x89abd
        addi x1, x1, -529
        sw x1, 32(x0)
        lb x2, 35(x0)
        lbu x3, 35(x0)
        lh x4, 34(x0)
        lhu x5, 34(x0)
        sb x1, 41(x0)
        sh x1, 46(x0)
        lw x6, 40(x0)
        lw x7, 44(x0)
        ebreak""",
    "branch_flush_and_links": """addi x1, x0, 1
        beq x1, x1, over
        addi x2, x0, 111    # must be flushed
        sw x1, 0(x0)        # must be flushed
over:   jal x3, sub1
        addi x4, x0, 4      # runs after the return
        jal x0, done
sub1:   addi x5, x3, 0      # link value used at once
        jalr x6, 0(x3)
        addi x2, x0, 222
done:   addi x7, x0, 3
loop:   addi x7, x7, -1
        bne x7, x0, loop    # depends on the instruction just before
        ebreak
        sw x1, 4(x0)        # nothing after ebreak may execute
        sw x1, 8(x0)""",
}


def random_program(seed, length=300):
    """Hazard-heavy straight-line code with forward branches and jumps. Few registers on purpose."""
    rng = random.Random(seed)
    reg = lambda: f"x{rng.randrange(0, 7)}"
    lines = ["addi x8, x0, 256"]  # data base pointer, never overwritten
    lines += [f"addi x{i}, x0, {rng.randrange(-2048, 2048)}" for i in range(1, 7)]
    for n in range(length):
        lines.append(f"L{n}:")
        kind = rng.choices(["r", "i", "sh", "load", "store", "upper", "branch", "jal", "jalr"],
                           [20, 15, 8, 18, 14, 5, 10, 5, 5])[0]
        ahead = f"L{min(n + rng.randrange(1, 5), length)}"
        if kind == "r":
            lines.append(f"{rng.choice(list(R))} {reg()}, {reg()}, {reg()}")
        elif kind == "i":
            lines.append(f"{rng.choice(list(I))} {reg()}, {reg()}, {rng.randrange(-2048, 2048)}")
        elif kind == "sh":
            lines.append(f"{rng.choice(list(SHIFT))} {reg()}, {reg()}, {rng.randrange(32)}")
        elif kind in ("load", "store"):
            op = rng.choice(list(LOADS if kind == "load" else STORES))
            size = {"b": 1, "h": 2, "w": 4}[op[1]]
            lines.append(f"{op} {reg()}, {rng.randrange(0, 32, size)}(x8)")
        elif kind == "upper":
            lines.append(f"{rng.choice(['lui', 'auipc'])} {reg()}, {rng.randrange(1 << 20)}")
        elif kind == "branch":
            lines.append(f"{rng.choice(list(BRANCHES))} {reg()}, {reg()}, {ahead}")
        elif kind == "jal":
            lines.append(f"jal {reg()}, {ahead}")
        else:  # auipc + jalr pair; branches only target labels, so the pair is never split
            skip = rng.randrange(0, 3)
            lines.append("auipc x7, 0")
            lines.append(f"jalr {reg()}, {8 + 4 * skip}(x7)")
            lines += [f"addi {reg()}, {reg()}, 1"] * skip
    lines.append(f"L{length}: ebreak")
    return "\n".join(lines)


def run_rtl(words):
    (BUILD / "prog.hex").write_text("".join(f"{w:08x}\n" for w in words))
    (BUILD / "state.txt").unlink(missing_ok=True)
    out = subprocess.run(["vvp", "sim.vvp"], cwd=BUILD, check=True, capture_output=True, text=True).stdout
    halted = [line for line in out.splitlines() if line.startswith("HALTED")]
    if not halted:
        raise RuntimeError(f"processor did not halt: {out}")
    values = [int(v, 16) for v in (BUILD / "state.txt").read_text().split()]
    return values[:32], values[32:], int(halted[0].split()[1])


def main():
    for text, word in KNOWN.items():
        assert assemble(text) == [word], f"assembler: {text} -> {assemble(text)[0]:08x}, want {word:08x}"
    BUILD.mkdir(exist_ok=True)
    subprocess.run(["iverilog", "-g2001", "-o", BUILD / "sim.vvp", ROOT / "rtl" / "cpu.v",
                    ROOT / "tb" / "tb_cpu.v"], check=True)
    programs = dict(DIRECTED)
    programs["sort"] = (ROOT / "programs" / "sort.s").read_text()
    programs.update({f"random_{s}": random_program(s) for s in range(200)})
    failures, executed = [], 0
    for name, source in programs.items():
        words = assemble(source)
        regs, mem, count = simulate(words)
        expected_mem = [int.from_bytes(mem[i:i + 4], "little") for i in range(0, len(mem), 4)]
        got_regs, got_mem, cycles = run_rtl(words)
        executed += count
        bad = [f"x{i}={g:08x} want {e:08x}" for i, (g, e) in enumerate(zip(got_regs, regs)) if g != e]
        bad += [f"mem[{4 * i:#x}]={g:08x} want {e:08x}"
                for i, (g, e) in enumerate(zip(got_mem, expected_mem)) if g != e]
        if bad:
            failures.append(name)
            print(f"{name}: {bad[:5]}")
        if name == "sort":
            data = [v - (1 << 32) if v >> 31 else v for v in got_mem[64:80]]
            assert data == sorted(data) and len(set(data)) == 16, "array is not sorted"
            print(f"sort: {count} instructions, {cycles} cycles, CPI = {cycles / count:.2f}")
    if failures:
        sys.exit(f"FAILED: {len(failures)} programs: {failures[:10]}")
    print(f"ALL TESTS PASSED ({len(programs)} programs, {executed} instructions compared)")


if __name__ == "__main__":
    main()
