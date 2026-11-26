# Store 16 pseudo-random words at 0x100, bubble sort them, then sum them into x10.
        addi x1, x0, 256        # base
        addi x2, x0, 16         # n
        addi x3, x0, 0          # i
        addi x4, x0, 1234       # seed
fill:   slli x5, x4, 5
        xor  x4, x4, x5
        srli x5, x4, 7
        xor  x4, x4, x5
        slli x6, x3, 2
        add  x6, x6, x1
        sw   x4, 0(x6)
        addi x3, x3, 1
        blt  x3, x2, fill
        addi x7, x2, -1         # passes
outer:  addi x3, x0, 0
        addi x6, x1, 0
inner:  lw   x8, 0(x6)
        lw   x9, 4(x6)
        bge  x9, x8, noswap
        sw   x9, 0(x6)
        sw   x8, 4(x6)
noswap: addi x6, x6, 4
        addi x3, x3, 1
        blt  x3, x7, inner
        addi x7, x7, -1
        bne  x7, x0, outer
        addi x10, x0, 0
        addi x3, x0, 0
        addi x6, x1, 0
sum:    lw   x8, 0(x6)
        add  x10, x10, x8       # load-use
        addi x6, x6, 4
        addi x3, x3, 1
        blt  x3, x2, sum
        ebreak
