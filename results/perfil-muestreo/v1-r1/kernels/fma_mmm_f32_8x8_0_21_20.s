00c73490      3  push	rbp
00c73491      0  mov	rbp, rsp
00c73494      0  and	rsp, 0xfffffffffffffff0
00c73498      1  lea	rsp, [rsp - 0xa0]
00c734a0      2  vmovaps	xmmword ptr [rsp], xmm6
00c734a5   2220  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c734ab     39  vmovaps	xmmword ptr [rsp + 0x20], xmm8
00c734b1     46  vmovaps	xmmword ptr [rsp + 0x30], xmm9
00c734b7      2  vmovaps	xmmword ptr [rsp + 0x40], xmm10
00c734bd      0  vmovaps	xmmword ptr [rsp + 0x50], xmm11
00c734c3      0  vmovaps	xmmword ptr [rsp + 0x60], xmm12
00c734c9      1  vmovaps	xmmword ptr [rsp + 0x70], xmm13
00c734cf     41  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c734d8      2  vmovaps	xmmword ptr [rsp + 0x90], xmm15
00c734e1      6  push	rdi
00c734e2     55  push	rsi
00c734e3      3  mov	rdi, rcx
00c734e6      0  push	rbx
00c734e7      1  push	r12
00c734e9      1  push	r13
00c734eb     16  push	r14
00c734ed      0  push	r15
00c734ef      0  sub	rsp, 8
00c734f3     45  stmxcsr	dword ptr [rsp + 4]
00c734f8     40  mov	rax, 0x1fc0
00c734ff      1  mov	dword ptr [rsp], eax
00c73502      1  ldmxcsr	dword ptr [rsp]
00c73506    202  sub	rdi, 0x28
00c7350a     69  add	rdi, 0x28
00c7350e      2  mov	rax, qword ptr [rdi]
00c73511     22  mov	r8, 0x1d
00c73518     70  cmp	rax, 0
00c7351c     12  cmovl	rax, r8
00c73520      2  cmp	rax, 0x1d
00c73524     20  cmovg	rax, r8
00c73528     54  lea	r8, [rip + 0xb]
00c7352f     75  movsxd	r9, dword ptr [r8 + rax*4]
00c73533    143  lea	r8, [r8 + r9]
00c73537     19  jmp	r8
00c735be      4  mov	rax, 0
00c735c5      3  jmp	0xc7400d
00c735ca     40  vzeroall
00c735cd    227  jmp	0xc7350a
00c735d2      4  mov	rbx, qword ptr [rdi + 0x18]
00c735d6      0  mov	rax, qword ptr [rdi + 0x10]
00c735da      0  mov	rcx, qword ptr [rdi + 8]
00c735de      0  test	rcx, rcx
00c735e1      0  je	0xc7350a
00c735e7    476  vmovaps	ymm12, ymmword ptr [rax]
00c735eb   2900  vbroadcastss	ymm14, dword ptr [rbx]
00c735f0     30  vfmadd231ps	ymm0, ymm12, ymm14
00c735f5   3994  vbroadcastss	ymm14, dword ptr [rbx + 4]
00c735fb    350  vfmadd231ps	ymm1, ymm12, ymm14
00c73600   3371  vbroadcastss	ymm14, dword ptr [rbx + 8]
00c73606     22  vfmadd231ps	ymm2, ymm12, ymm14
00c7360b   2873  vbroadcastss	ymm14, dword ptr [rbx + 0xc]
00c73611    330  vfmadd231ps	ymm3, ymm12, ymm14
00c73616   3060  vbroadcastss	ymm14, dword ptr [rbx + 0x10]
00c7361c     42  vfmadd231ps	ymm4, ymm12, ymm14
00c73621   4122  vbroadcastss	ymm14, dword ptr [rbx + 0x14]
00c73627    364  vfmadd231ps	ymm5, ymm12, ymm14
00c7362c   3255  vbroadcastss	ymm14, dword ptr [rbx + 0x18]
00c73632     13  vfmadd231ps	ymm6, ymm12, ymm14
00c73637   2462  vbroadcastss	ymm14, dword ptr [rbx + 0x1c]
00c7363d    276  vfmadd231ps	ymm7, ymm12, ymm14
00c73642   2268  add	rax, 0x20
00c73646     24  add	rbx, 0x20
00c7364a   2200  dec	rcx
00c7364d      0  jne	0xc735e7
00c7364f      2  jmp	0xc7350a
00c73d5f      4  mov	r8, qword ptr [rdi + 8]
00c73d63      1  mov	rsi, qword ptr [rdi + 0x10]
00c73d67      0  mov	rbx, qword ptr [rdi + 0x18]
00c73d6b      7  lea	r9, [r8 + rbx]
00c73d6f      0  lea	r10, [r8 + rbx*2]
00c73d73     21  lea	r12, [r8 + rbx*4]
00c73d77      0  lea	r11, [r10 + rbx]
00c73d7b      7  lea	r13, [r12 + rbx]
00c73d7f      3  lea	r14, [r12 + rbx*2]
00c73d83      6  lea	r15, [r13 + rbx*2]
00c73d88     55  vextractps	dword ptr [r8], xmm0, 0
00c73d8e     94  add	r8, rsi
00c73d91     23  vextractps	dword ptr [r9], xmm1, 0
00c73d97     20  add	r9, rsi
00c73d9a      4  vextractps	dword ptr [r10], xmm2, 0
00c73da0      4  add	r10, rsi
00c73da3      6  vextractps	dword ptr [r11], xmm3, 0
00c73da9     21  add	r11, rsi
00c73dac      1  vextractps	dword ptr [r12], xmm4, 0
00c73db3     16  add	r12, rsi
00c73db6      7  vextractps	dword ptr [r13], xmm5, 0
00c73dbd      9  add	r13, rsi
00c73dc0      1  vextractps	dword ptr [r14], xmm6, 0
00c73dc6     28  add	r14, rsi
00c73dc9      8  vextractps	dword ptr [r15], xmm7, 0
00c73dcf      9  add	r15, rsi
00c73dd2     63  vextractps	dword ptr [r8], xmm0, 1
00c73dd8     97  add	r8, rsi
00c73ddb     31  vextractps	dword ptr [r9], xmm1, 1
00c73de1     12  add	r9, rsi
00c73de4      4  vextractps	dword ptr [r10], xmm2, 1
00c73dea     22  add	r10, rsi
00c73ded      7  vextractps	dword ptr [r11], xmm3, 1
00c73df3     30  add	r11, rsi
00c73df6      2  vextractps	dword ptr [r12], xmm4, 1
00c73dfd     32  add	r12, rsi
00c73e00     11  vextractps	dword ptr [r13], xmm5, 1
00c73e07     18  add	r13, rsi
00c73e0a      3  vextractps	dword ptr [r14], xmm6, 1
00c73e10     52  add	r14, rsi
00c73e13      8  vextractps	dword ptr [r15], xmm7, 1
00c73e19     23  add	r15, rsi
00c73e1c     69  vextractps	dword ptr [r8], xmm0, 2
00c73e22    149  add	r8, rsi
00c73e25     13  vextractps	dword ptr [r9], xmm1, 2
00c73e2b     26  add	r9, rsi
00c73e2e      5  vextractps	dword ptr [r10], xmm2, 2
00c73e34     17  add	r10, rsi
00c73e37      7  vextractps	dword ptr [r11], xmm3, 2
00c73e3d     41  add	r11, rsi
00c73e40      7  vextractps	dword ptr [r12], xmm4, 2
00c73e47     29  add	r12, rsi
00c73e4a      4  vextractps	dword ptr [r13], xmm5, 2
00c73e51     12  add	r13, rsi
00c73e54     19  vextractps	dword ptr [r14], xmm6, 2
00c73e5a     21  add	r14, rsi
00c73e5d     21  vextractps	dword ptr [r15], xmm7, 2
00c73e63     16  add	r15, rsi
00c73e66     62  vextractps	dword ptr [r8], xmm0, 3
00c73e6c    116  add	r8, rsi
00c73e6f     14  vextractps	dword ptr [r9], xmm1, 3
00c73e75     28  add	r9, rsi
00c73e78      5  vextractps	dword ptr [r10], xmm2, 3
00c73e7e     15  add	r10, rsi
00c73e81     11  vextractps	dword ptr [r11], xmm3, 3
00c73e87     48  add	r11, rsi
00c73e8a     10  vextractps	dword ptr [r12], xmm4, 3
00c73e91     14  add	r12, rsi
00c73e94     12  vextractps	dword ptr [r13], xmm5, 3
00c73e9b     26  add	r13, rsi
00c73e9e     27  vextractps	dword ptr [r14], xmm6, 3
00c73ea4     33  add	r14, rsi
00c73ea7     15  vextractps	dword ptr [r15], xmm7, 3
00c73ead     33  add	r15, rsi
00c73eb0      0  vperm2f128	ymm0, ymm0, ymm0, 1
00c73eb6     80  vperm2f128	ymm1, ymm1, ymm1, 1
00c73ebc     30  vperm2f128	ymm2, ymm2, ymm2, 1
00c73ec2     27  vperm2f128	ymm3, ymm3, ymm3, 1
00c73ec8     27  vperm2f128	ymm4, ymm4, ymm4, 1
00c73ece     18  vperm2f128	ymm5, ymm5, ymm5, 1
00c73ed4     57  vperm2f128	ymm6, ymm6, ymm6, 1
00c73eda     32  vperm2f128	ymm7, ymm7, ymm7, 1
00c73ee0     65  vextractps	dword ptr [r8], xmm0, 0
00c73ee6    114  add	r8, rsi
00c73ee9      1  vextractps	dword ptr [r9], xmm1, 0
00c73eef     68  add	r9, rsi
00c73ef2      0  vextractps	dword ptr [r10], xmm2, 0
00c73ef8     36  add	r10, rsi
00c73efb      0  vextractps	dword ptr [r11], xmm3, 0
00c73f01     57  add	r11, rsi
00c73f04      2  vextractps	dword ptr [r12], xmm4, 0
00c73f0b     33  add	r12, rsi
00c73f0e      1  vextractps	dword ptr [r13], xmm5, 0
00c73f15     45  add	r13, rsi
00c73f18      1  vextractps	dword ptr [r14], xmm6, 0
00c73f1e     44  add	r14, rsi
00c73f21      4  vextractps	dword ptr [r15], xmm7, 0
00c73f27     79  add	r15, rsi
00c73f2a     54  vextractps	dword ptr [r8], xmm0, 1
00c73f30    111  add	r8, rsi
00c73f33      4  vextractps	dword ptr [r9], xmm1, 1
00c73f39     37  add	r9, rsi
00c73f3c      9  vextractps	dword ptr [r10], xmm2, 1
00c73f42     46  add	r10, rsi
00c73f45     13  vextractps	dword ptr [r11], xmm3, 1
00c73f4b     26  add	r11, rsi
00c73f4e     12  vextractps	dword ptr [r12], xmm4, 1
00c73f55     28  add	r12, rsi
00c73f58     18  vextractps	dword ptr [r13], xmm5, 1
00c73f5f     35  add	r13, rsi
00c73f62      6  vextractps	dword ptr [r14], xmm6, 1
00c73f68     37  add	r14, rsi
00c73f6b      2  vextractps	dword ptr [r15], xmm7, 1
00c73f71     44  add	r15, rsi
00c73f74     61  vextractps	dword ptr [r8], xmm0, 2
00c73f7a    101  add	r8, rsi
00c73f7d      5  vextractps	dword ptr [r9], xmm1, 2
00c73f83     32  add	r9, rsi
00c73f86      6  vextractps	dword ptr [r10], xmm2, 2
00c73f8c     47  add	r10, rsi
00c73f8f     14  vextractps	dword ptr [r11], xmm3, 2
00c73f95     22  add	r11, rsi
00c73f98     17  vextractps	dword ptr [r12], xmm4, 2
00c73f9f     14  add	r12, rsi
00c73fa2     10  vextractps	dword ptr [r13], xmm5, 2
00c73fa9     29  add	r13, rsi
00c73fac      6  vextractps	dword ptr [r14], xmm6, 2
00c73fb2     34  add	r14, rsi
00c73fb5      9  vextractps	dword ptr [r15], xmm7, 2
00c73fbb     36  add	r15, rsi
00c73fbe     63  vextractps	dword ptr [r8], xmm0, 3
00c73fc4     88  add	r8, rsi
00c73fc7      3  vextractps	dword ptr [r9], xmm1, 3
00c73fcd     29  add	r9, rsi
00c73fd0      4  vextractps	dword ptr [r10], xmm2, 3
00c73fd6     25  add	r10, rsi
00c73fd9      3  vextractps	dword ptr [r11], xmm3, 3
00c73fdf     49  add	r11, rsi
00c73fe2      6  vextractps	dword ptr [r12], xmm4, 3
00c73fe9     37  add	r12, rsi
00c73fec      4  vextractps	dword ptr [r13], xmm5, 3
00c73ff3     45  add	r13, rsi
00c73ff6      8  vextractps	dword ptr [r14], xmm6, 3
00c73ffc     20  add	r14, rsi
00c73fff      7  vextractps	dword ptr [r15], xmm7, 3
00c74005     20  add	r15, rsi
00c74008      7  jmp	0xc7350a
00c7400d      6  ldmxcsr	dword ptr [rsp + 4]
00c74012    179  add	rsp, 8
00c74016      0  pop	r15
00c74018      1  pop	r14
00c7401a      1  pop	r13
00c7401c     48  pop	r12
00c7401e      0  pop	rbx
00c7401f      1  pop	rsi
00c74020      0  pop	rdi
00c74021     40  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
00c7402a      3  vmovaps	xmm14, xmmword ptr [rsp + 0x80]
00c74033      0  vmovaps	xmm13, xmmword ptr [rsp + 0x70]
00c74039      2  vmovaps	xmm12, xmmword ptr [rsp + 0x60]
00c7403f     34  vmovaps	xmm11, xmmword ptr [rsp + 0x50]
00c74045      0  vmovaps	xmm10, xmmword ptr [rsp + 0x40]
00c7404b      0  vmovaps	xmm9, xmmword ptr [rsp + 0x30]
00c74051      0  vmovaps	xmm8, xmmword ptr [rsp + 0x20]
00c74057     32  vmovaps	xmm7, xmmword ptr [rsp + 0x10]
00c7405d      0  vmovaps	xmm6, xmmword ptr [rsp]
00c74062      0  mov	rsp, rbp
00c74065      0  pop	rbp
00c74066     40  ret
