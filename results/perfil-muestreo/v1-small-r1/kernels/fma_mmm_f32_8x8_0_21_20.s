00c73490      0  push	rbp
00c73491      0  mov	rbp, rsp
00c73494      0  and	rsp, 0xfffffffffffffff0
00c73498      0  lea	rsp, [rsp - 0xa0]
00c734a0      0  vmovaps	xmmword ptr [rsp], xmm6
00c734a5   2272  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c734ab     50  vmovaps	xmmword ptr [rsp + 0x20], xmm8
00c734b1      9  vmovaps	xmmword ptr [rsp + 0x30], xmm9
00c734b7      0  vmovaps	xmmword ptr [rsp + 0x40], xmm10
00c734bd      0  vmovaps	xmmword ptr [rsp + 0x50], xmm11
00c734c3      0  vmovaps	xmmword ptr [rsp + 0x60], xmm12
00c734c9      1  vmovaps	xmmword ptr [rsp + 0x70], xmm13
00c734cf     35  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c734d8      1  vmovaps	xmmword ptr [rsp + 0x90], xmm15
00c734e1      1  push	rdi
00c734e2     15  push	rsi
00c734e3      0  mov	rdi, rcx
00c734e6      0  push	rbx
00c734e7      0  push	r12
00c734e9      0  push	r13
00c734eb     16  push	r14
00c734ed      0  push	r15
00c734ef      0  sub	rsp, 8
00c734f3     11  stmxcsr	dword ptr [rsp + 4]
00c734f8     20  mov	rax, 0x1fc0
00c734ff      0  mov	dword ptr [rsp], eax
00c73502      0  ldmxcsr	dword ptr [rsp]
00c73506    118  sub	rdi, 0x28
00c7350a     36  add	rdi, 0x28
00c7350e      1  mov	rax, qword ptr [rdi]
00c73511     10  mov	r8, 0x1d
00c73518     48  cmp	rax, 0
00c7351c     12  cmovl	rax, r8
00c73520      6  cmp	rax, 0x1d
00c73524     11  cmovg	rax, r8
00c73528     28  lea	r8, [rip + 0xb]
00c7352f     38  movsxd	r9, dword ptr [r8 + rax*4]
00c73533    112  lea	r8, [r8 + r9]
00c73537     20  jmp	r8
00c735be      7  mov	rax, 0
00c735c5      1  jmp	0xc7400d
00c735ca     20  vzeroall
00c735cd     97  jmp	0xc7350a
00c735d2      4  mov	rbx, qword ptr [rdi + 0x18]
00c735d6      0  mov	rax, qword ptr [rdi + 0x10]
00c735da      0  mov	rcx, qword ptr [rdi + 8]
00c735de      0  test	rcx, rcx
00c735e1      0  je	0xc7350a
00c735e7    221  vmovaps	ymm12, ymmword ptr [rax]
00c735eb    710  vbroadcastss	ymm14, dword ptr [rbx]
00c735f0     16  vfmadd231ps	ymm0, ymm12, ymm14
00c735f5   1054  vbroadcastss	ymm14, dword ptr [rbx + 4]
00c735fb    146  vfmadd231ps	ymm1, ymm12, ymm14
00c73600    817  vbroadcastss	ymm14, dword ptr [rbx + 8]
00c73606      7  vfmadd231ps	ymm2, ymm12, ymm14
00c7360b    753  vbroadcastss	ymm14, dword ptr [rbx + 0xc]
00c73611    128  vfmadd231ps	ymm3, ymm12, ymm14
00c73616    838  vbroadcastss	ymm14, dword ptr [rbx + 0x10]
00c7361c      9  vfmadd231ps	ymm4, ymm12, ymm14
00c73621   1074  vbroadcastss	ymm14, dword ptr [rbx + 0x14]
00c73627    143  vfmadd231ps	ymm5, ymm12, ymm14
00c7362c    835  vbroadcastss	ymm14, dword ptr [rbx + 0x18]
00c73632      6  vfmadd231ps	ymm6, ymm12, ymm14
00c73637    681  vbroadcastss	ymm14, dword ptr [rbx + 0x1c]
00c7363d    102  vfmadd231ps	ymm7, ymm12, ymm14
00c73642    646  add	rax, 0x20
00c73646      4  add	rbx, 0x20
00c7364a    593  dec	rcx
00c7364d      0  jne	0xc735e7
00c7364f      2  jmp	0xc7350a
00c73d5f      3  mov	r8, qword ptr [rdi + 8]
00c73d63      2  mov	rsi, qword ptr [rdi + 0x10]
00c73d67      0  mov	rbx, qword ptr [rdi + 0x18]
00c73d6b      3  lea	r9, [r8 + rbx]
00c73d6f      0  lea	r10, [r8 + rbx*2]
00c73d73      9  lea	r12, [r8 + rbx*4]
00c73d77      0  lea	r11, [r10 + rbx]
00c73d7b      2  lea	r13, [r12 + rbx]
00c73d7f      2  lea	r14, [r12 + rbx*2]
00c73d83      2  lea	r15, [r13 + rbx*2]
00c73d88     24  vextractps	dword ptr [r8], xmm0, 0
00c73d8e     39  add	r8, rsi
00c73d91      5  vextractps	dword ptr [r9], xmm1, 0
00c73d97      5  add	r9, rsi
00c73d9a      2  vextractps	dword ptr [r10], xmm2, 0
00c73da0      6  add	r10, rsi
00c73da3      1  vextractps	dword ptr [r11], xmm3, 0
00c73da9     11  add	r11, rsi
00c73dac      0  vextractps	dword ptr [r12], xmm4, 0
00c73db3      5  add	r12, rsi
00c73db6      1  vextractps	dword ptr [r13], xmm5, 0
00c73dbd      6  add	r13, rsi
00c73dc0      0  vextractps	dword ptr [r14], xmm6, 0
00c73dc6     11  add	r14, rsi
00c73dc9      5  vextractps	dword ptr [r15], xmm7, 0
00c73dcf      5  add	r15, rsi
00c73dd2     19  vextractps	dword ptr [r8], xmm0, 1
00c73dd8     36  add	r8, rsi
00c73ddb     18  vextractps	dword ptr [r9], xmm1, 1
00c73de1     10  add	r9, rsi
00c73de4      0  vextractps	dword ptr [r10], xmm2, 1
00c73dea      8  add	r10, rsi
00c73ded      6  vextractps	dword ptr [r11], xmm3, 1
00c73df3     22  add	r11, rsi
00c73df6      0  vextractps	dword ptr [r12], xmm4, 1
00c73dfd     13  add	r12, rsi
00c73e00      4  vextractps	dword ptr [r13], xmm5, 1
00c73e07     11  add	r13, rsi
00c73e0a      1  vextractps	dword ptr [r14], xmm6, 1
00c73e10     33  add	r14, rsi
00c73e13      4  vextractps	dword ptr [r15], xmm7, 1
00c73e19      8  add	r15, rsi
00c73e1c     33  vextractps	dword ptr [r8], xmm0, 2
00c73e22     79  add	r8, rsi
00c73e25      3  vextractps	dword ptr [r9], xmm1, 2
00c73e2b     15  add	r9, rsi
00c73e2e      3  vextractps	dword ptr [r10], xmm2, 2
00c73e34     18  add	r10, rsi
00c73e37      2  vextractps	dword ptr [r11], xmm3, 2
00c73e3d     20  add	r11, rsi
00c73e40      3  vextractps	dword ptr [r12], xmm4, 2
00c73e47     14  add	r12, rsi
00c73e4a      5  vextractps	dword ptr [r13], xmm5, 2
00c73e51      8  add	r13, rsi
00c73e54     12  vextractps	dword ptr [r14], xmm6, 2
00c73e5a     10  add	r14, rsi
00c73e5d      9  vextractps	dword ptr [r15], xmm7, 2
00c73e63     11  add	r15, rsi
00c73e66      7  vextractps	dword ptr [r8], xmm0, 3
00c73e6c     68  add	r8, rsi
00c73e6f      5  vextractps	dword ptr [r9], xmm1, 3
00c73e75     16  add	r9, rsi
00c73e78      0  vextractps	dword ptr [r10], xmm2, 3
00c73e7e      4  add	r10, rsi
00c73e81      9  vextractps	dword ptr [r11], xmm3, 3
00c73e87     14  add	r11, rsi
00c73e8a      1  vextractps	dword ptr [r12], xmm4, 3
00c73e91      9  add	r12, rsi
00c73e94      9  vextractps	dword ptr [r13], xmm5, 3
00c73e9b      7  add	r13, rsi
00c73e9e     17  vextractps	dword ptr [r14], xmm6, 3
00c73ea4     20  add	r14, rsi
00c73ea7     15  vextractps	dword ptr [r15], xmm7, 3
00c73ead     13  add	r15, rsi
00c73eb0      0  vperm2f128	ymm0, ymm0, ymm0, 1
00c73eb6     53  vperm2f128	ymm1, ymm1, ymm1, 1
00c73ebc     13  vperm2f128	ymm2, ymm2, ymm2, 1
00c73ec2     15  vperm2f128	ymm3, ymm3, ymm3, 1
00c73ec8     21  vperm2f128	ymm4, ymm4, ymm4, 1
00c73ece     12  vperm2f128	ymm5, ymm5, ymm5, 1
00c73ed4     23  vperm2f128	ymm6, ymm6, ymm6, 1
00c73eda     14  vperm2f128	ymm7, ymm7, ymm7, 1
00c73ee0     35  vextractps	dword ptr [r8], xmm0, 0
00c73ee6     53  add	r8, rsi
00c73ee9      1  vextractps	dword ptr [r9], xmm1, 0
00c73eef     33  add	r9, rsi
00c73ef2      0  vextractps	dword ptr [r10], xmm2, 0
00c73ef8     29  add	r10, rsi
00c73efb      0  vextractps	dword ptr [r11], xmm3, 0
00c73f01     26  add	r11, rsi
00c73f04      0  vextractps	dword ptr [r12], xmm4, 0
00c73f0b     19  add	r12, rsi
00c73f0e      1  vextractps	dword ptr [r13], xmm5, 0
00c73f15     49  add	r13, rsi
00c73f18      1  vextractps	dword ptr [r14], xmm6, 0
00c73f1e     16  add	r14, rsi
00c73f21      1  vextractps	dword ptr [r15], xmm7, 0
00c73f27     29  add	r15, rsi
00c73f2a     26  vextractps	dword ptr [r8], xmm0, 1
00c73f30     54  add	r8, rsi
00c73f33      0  vextractps	dword ptr [r9], xmm1, 1
00c73f39     17  add	r9, rsi
00c73f3c      3  vextractps	dword ptr [r10], xmm2, 1
00c73f42     22  add	r10, rsi
00c73f45     11  vextractps	dword ptr [r11], xmm3, 1
00c73f4b     12  add	r11, rsi
00c73f4e      9  vextractps	dword ptr [r12], xmm4, 1
00c73f55      9  add	r12, rsi
00c73f58      9  vextractps	dword ptr [r13], xmm5, 1
00c73f5f     15  add	r13, rsi
00c73f62      1  vextractps	dword ptr [r14], xmm6, 1
00c73f68     20  add	r14, rsi
00c73f6b      2  vextractps	dword ptr [r15], xmm7, 1
00c73f71     24  add	r15, rsi
00c73f74     21  vextractps	dword ptr [r8], xmm0, 2
00c73f7a     39  add	r8, rsi
00c73f7d      2  vextractps	dword ptr [r9], xmm1, 2
00c73f83     19  add	r9, rsi
00c73f86      2  vextractps	dword ptr [r10], xmm2, 2
00c73f8c     20  add	r10, rsi
00c73f8f      6  vextractps	dword ptr [r11], xmm3, 2
00c73f95     12  add	r11, rsi
00c73f98      8  vextractps	dword ptr [r12], xmm4, 2
00c73f9f      5  add	r12, rsi
00c73fa2     19  vextractps	dword ptr [r13], xmm5, 2
00c73fa9     14  add	r13, rsi
00c73fac      2  vextractps	dword ptr [r14], xmm6, 2
00c73fb2     16  add	r14, rsi
00c73fb5      1  vextractps	dword ptr [r15], xmm7, 2
00c73fbb     14  add	r15, rsi
00c73fbe     35  vextractps	dword ptr [r8], xmm0, 3
00c73fc4     47  add	r8, rsi
00c73fc7      1  vextractps	dword ptr [r9], xmm1, 3
00c73fcd     22  add	r9, rsi
00c73fd0      1  vextractps	dword ptr [r10], xmm2, 3
00c73fd6     17  add	r10, rsi
00c73fd9      2  vextractps	dword ptr [r11], xmm3, 3
00c73fdf     19  add	r11, rsi
00c73fe2      6  vextractps	dword ptr [r12], xmm4, 3
00c73fe9     20  add	r12, rsi
00c73fec      3  vextractps	dword ptr [r13], xmm5, 3
00c73ff3     20  add	r13, rsi
00c73ff6      1  vextractps	dword ptr [r14], xmm6, 3
00c73ffc     15  add	r14, rsi
00c73fff      3  vextractps	dword ptr [r15], xmm7, 3
00c74005      8  add	r15, rsi
00c74008      3  jmp	0xc7350a
00c7400d      3  ldmxcsr	dword ptr [rsp + 4]
00c74012     66  add	rsp, 8
00c74016      0  pop	r15
00c74018      0  pop	r14
00c7401a      0  pop	r13
00c7401c     21  pop	r12
00c7401e      0  pop	rbx
00c7401f      0  pop	rsi
00c74020      1  pop	rdi
00c74021     20  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
00c7402a      0  vmovaps	xmm14, xmmword ptr [rsp + 0x80]
00c74033      0  vmovaps	xmm13, xmmword ptr [rsp + 0x70]
00c74039      0  vmovaps	xmm12, xmmword ptr [rsp + 0x60]
00c7403f     19  vmovaps	xmm11, xmmword ptr [rsp + 0x50]
00c74045      0  vmovaps	xmm10, xmmword ptr [rsp + 0x40]
00c7404b      0  vmovaps	xmm9, xmmword ptr [rsp + 0x30]
00c74051      0  vmovaps	xmm8, xmmword ptr [rsp + 0x20]
00c74057     13  vmovaps	xmm7, xmmword ptr [rsp + 0x10]
00c7405d      0  vmovaps	xmm6, xmmword ptr [rsp]
00c74062      0  mov	rsp, rbp
00c74065      0  pop	rbp
00c74066     19  ret
