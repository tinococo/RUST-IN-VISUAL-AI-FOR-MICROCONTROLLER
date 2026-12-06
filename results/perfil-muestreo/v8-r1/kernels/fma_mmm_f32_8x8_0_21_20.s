00c73490      3  push	rbp
00c73491      0  mov	rbp, rsp
00c73494      1  and	rsp, 0xfffffffffffffff0
00c73498      0  lea	rsp, [rsp - 0xa0]
00c734a0      1  vmovaps	xmmword ptr [rsp], xmm6
00c734a5    839  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c734ab     13  vmovaps	xmmword ptr [rsp + 0x20], xmm8
00c734b1      8  vmovaps	xmmword ptr [rsp + 0x30], xmm9
00c734b7      2  vmovaps	xmmword ptr [rsp + 0x40], xmm10
00c734bd      0  vmovaps	xmmword ptr [rsp + 0x50], xmm11
00c734c3      0  vmovaps	xmmword ptr [rsp + 0x60], xmm12
00c734c9      1  vmovaps	xmmword ptr [rsp + 0x70], xmm13
00c734cf     16  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c734d8      0  vmovaps	xmmword ptr [rsp + 0x90], xmm15
00c734e1      0  push	rdi
00c734e2      7  push	rsi
00c734e3      1  mov	rdi, rcx
00c734e6      0  push	rbx
00c734e7      0  push	r12
00c734e9      0  push	r13
00c734eb      6  push	r14
00c734ed      0  push	r15
00c734ef      0  sub	rsp, 8
00c734f3      5  stmxcsr	dword ptr [rsp + 4]
00c734f8      8  mov	rax, 0x1fc0
00c734ff      0  mov	dword ptr [rsp], eax
00c73502      0  ldmxcsr	dword ptr [rsp]
00c73506     53  sub	rdi, 0x28
00c7350a     12  add	rdi, 0x28
00c7350e      0  mov	rax, qword ptr [rdi]
00c73511      9  mov	r8, 0x1d
00c73518     21  cmp	rax, 0
00c7351c      2  cmovl	rax, r8
00c73520      4  cmp	rax, 0x1d
00c73524      3  cmovg	rax, r8
00c73528     14  lea	r8, [rip + 0xb]
00c7352f     13  movsxd	r9, dword ptr [r8 + rax*4]
00c73533     36  lea	r8, [r8 + r9]
00c73537     11  jmp	r8
00c735be      1  mov	rax, 0
00c735c5      0  jmp	0xc7400d
00c735ca      9  vzeroall
00c735cd     41  jmp	0xc7350a
00c735d2      1  mov	rbx, qword ptr [rdi + 0x18]
00c735d6      2  mov	rax, qword ptr [rdi + 0x10]
00c735da      0  mov	rcx, qword ptr [rdi + 8]
00c735de      0  test	rcx, rcx
00c735e1      0  je	0xc7350a
00c735e7     79  vmovaps	ymm12, ymmword ptr [rax]
00c735eb    338  vbroadcastss	ymm14, dword ptr [rbx]
00c735f0     21  vfmadd231ps	ymm0, ymm12, ymm14
00c735f5    369  vbroadcastss	ymm14, dword ptr [rbx + 4]
00c735fb     52  vfmadd231ps	ymm1, ymm12, ymm14
00c73600    230  vbroadcastss	ymm14, dword ptr [rbx + 8]
00c73606      2  vfmadd231ps	ymm2, ymm12, ymm14
00c7360b    251  vbroadcastss	ymm14, dword ptr [rbx + 0xc]
00c73611     56  vfmadd231ps	ymm3, ymm12, ymm14
00c73616    266  vbroadcastss	ymm14, dword ptr [rbx + 0x10]
00c7361c     12  vfmadd231ps	ymm4, ymm12, ymm14
00c73621    334  vbroadcastss	ymm14, dword ptr [rbx + 0x14]
00c73627     47  vfmadd231ps	ymm5, ymm12, ymm14
00c7362c    256  vbroadcastss	ymm14, dword ptr [rbx + 0x18]
00c73632      1  vfmadd231ps	ymm6, ymm12, ymm14
00c73637    204  vbroadcastss	ymm14, dword ptr [rbx + 0x1c]
00c7363d     41  vfmadd231ps	ymm7, ymm12, ymm14
00c73642    196  add	rax, 0x20
00c73646      1  add	rbx, 0x20
00c7364a    156  dec	rcx
00c7364d      0  jne	0xc735e7
00c7364f      0  jmp	0xc7350a
00c73851      1  vmovups	ymm8, ymmword ptr [rax]
00c73855      0  vaddps	ymm0, ymm8, ymm0
00c73859      0  vaddps	ymm1, ymm8, ymm1
00c7385d      0  vaddps	ymm2, ymm8, ymm2
00c73861      0  vaddps	ymm3, ymm8, ymm3
00c73865      0  vaddps	ymm4, ymm8, ymm4
00c73869      0  vaddps	ymm5, ymm8, ymm5
00c7386d      0  vaddps	ymm6, ymm8, ymm6
00c73871      0  vaddps	ymm7, ymm8, ymm7
00c73875      0  jmp	0xc7350a
00c73bff      1  mov	rsi, qword ptr [rdi + 0x10]
00c73c03      0  mov	rbx, qword ptr [rdi + 0x18]
00c73c07      0  mov	eax, 0
00c73c0c      0  pinsrd	xmm14, eax, 0
00c73c13    403  add	eax, esi
00c73c15      0  pinsrd	xmm14, eax, 1
00c73c1c     18  add	eax, esi
00c73c1e      0  pinsrd	xmm14, eax, 2
00c73c25      0  add	eax, esi
00c73c27      0  pinsrd	xmm14, eax, 3
00c73c2e      0  add	eax, esi
00c73c30      0  pinsrd	xmm15, eax, 0
00c73c37      2  add	eax, esi
00c73c39      0  pinsrd	xmm15, eax, 1
00c73c40      0  add	eax, esi
00c73c42      0  pinsrd	xmm15, eax, 2
00c73c49      0  add	eax, esi
00c73c4b     10  pinsrd	xmm15, eax, 3
00c73c52      0  add	eax, esi
00c73c54      0  vperm2f128	ymm14, ymm14, ymm15, 0x20
00c73c5a    330  vpcmpeqd	ymm15, ymm15, ymm15
00c73c5f      7  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c73c65     66  add	r10, rbx
00c73c68      0  vaddps	ymm0, ymm0, ymm12
00c73c6d      4  vpcmpeqd	ymm15, ymm15, ymm15
00c73c72      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c73c78      3  add	r10, rbx
00c73c7b      0  vaddps	ymm1, ymm1, ymm12
00c73c80      3  vpcmpeqd	ymm15, ymm15, ymm15
00c73c85      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c73c8b      4  add	r10, rbx
00c73c8e      0  vaddps	ymm2, ymm2, ymm12
00c73c93      4  vpcmpeqd	ymm15, ymm15, ymm15
00c73c98      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c73c9e      6  add	r10, rbx
00c73ca1      0  vaddps	ymm3, ymm3, ymm12
00c73ca6      3  vpcmpeqd	ymm15, ymm15, ymm15
00c73cab      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c73cb1      7  add	r10, rbx
00c73cb4      0  vaddps	ymm4, ymm4, ymm12
00c73cb9      5  vpcmpeqd	ymm15, ymm15, ymm15
00c73cbe      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c73cc4      2  add	r10, rbx
00c73cc7      0  vaddps	ymm5, ymm5, ymm12
00c73ccc      1  vpcmpeqd	ymm15, ymm15, ymm15
00c73cd1      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c73cd7      3  add	r10, rbx
00c73cda      0  vaddps	ymm6, ymm6, ymm12
00c73cdf      1  vpcmpeqd	ymm15, ymm15, ymm15
00c73ce4      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c73cea      5  add	r10, rbx
00c73ced      0  vaddps	ymm7, ymm7, ymm12
00c73cf2      0  jmp	0xc7350a
00c73d5f      1  mov	r8, qword ptr [rdi + 8]
00c73d63      2  mov	rsi, qword ptr [rdi + 0x10]
00c73d67      0  mov	rbx, qword ptr [rdi + 0x18]
00c73d6b      0  lea	r9, [r8 + rbx]
00c73d6f      0  lea	r10, [r8 + rbx*2]
00c73d73      3  lea	r12, [r8 + rbx*4]
00c73d77      1  lea	r11, [r10 + rbx]
00c73d7b      0  lea	r13, [r12 + rbx]
00c73d7f      0  lea	r14, [r12 + rbx*2]
00c73d83      0  lea	r15, [r13 + rbx*2]
00c73d88      3  vextractps	dword ptr [r8], xmm0, 0
00c73d8e      9  add	r8, rsi
00c73d91      3  vextractps	dword ptr [r9], xmm1, 0
00c73d97      0  add	r9, rsi
00c73d9a      0  vextractps	dword ptr [r10], xmm2, 0
00c73da0      0  add	r10, rsi
00c73da3      1  vextractps	dword ptr [r11], xmm3, 0
00c73da9      8  add	r11, rsi
00c73dac      0  vextractps	dword ptr [r12], xmm4, 0
00c73db3      5  add	r12, rsi
00c73db6      1  vextractps	dword ptr [r13], xmm5, 0
00c73dbd      1  add	r13, rsi
00c73dc0      0  vextractps	dword ptr [r14], xmm6, 0
00c73dc6      4  add	r14, rsi
00c73dc9      1  vextractps	dword ptr [r15], xmm7, 0
00c73dcf      2  add	r15, rsi
00c73dd2      6  vextractps	dword ptr [r8], xmm0, 1
00c73dd8      8  add	r8, rsi
00c73ddb      3  vextractps	dword ptr [r9], xmm1, 1
00c73de1      3  add	r9, rsi
00c73de4      0  vextractps	dword ptr [r10], xmm2, 1
00c73dea      3  add	r10, rsi
00c73ded      2  vextractps	dword ptr [r11], xmm3, 1
00c73df3      5  add	r11, rsi
00c73df6      0  vextractps	dword ptr [r12], xmm4, 1
00c73dfd      6  add	r12, rsi
00c73e00      1  vextractps	dword ptr [r13], xmm5, 1
00c73e07      3  add	r13, rsi
00c73e0a      0  vextractps	dword ptr [r14], xmm6, 1
00c73e10      7  add	r14, rsi
00c73e13      0  vextractps	dword ptr [r15], xmm7, 1
00c73e19      5  add	r15, rsi
00c73e1c      8  vextractps	dword ptr [r8], xmm0, 2
00c73e22     11  add	r8, rsi
00c73e25      7  vextractps	dword ptr [r9], xmm1, 2
00c73e2b      5  add	r9, rsi
00c73e2e      1  vextractps	dword ptr [r10], xmm2, 2
00c73e34      2  add	r10, rsi
00c73e37      5  vextractps	dword ptr [r11], xmm3, 2
00c73e3d      9  add	r11, rsi
00c73e40      1  vextractps	dword ptr [r12], xmm4, 2
00c73e47      4  add	r12, rsi
00c73e4a      1  vextractps	dword ptr [r13], xmm5, 2
00c73e51      4  add	r13, rsi
00c73e54      2  vextractps	dword ptr [r14], xmm6, 2
00c73e5a      5  add	r14, rsi
00c73e5d      4  vextractps	dword ptr [r15], xmm7, 2
00c73e63      7  add	r15, rsi
00c73e66      1  vextractps	dword ptr [r8], xmm0, 3
00c73e6c     22  add	r8, rsi
00c73e6f      5  vextractps	dword ptr [r9], xmm1, 3
00c73e75     10  add	r9, rsi
00c73e78      0  vextractps	dword ptr [r10], xmm2, 3
00c73e7e      4  add	r10, rsi
00c73e81      0  vextractps	dword ptr [r11], xmm3, 3
00c73e87     11  add	r11, rsi
00c73e8a      0  vextractps	dword ptr [r12], xmm4, 3
00c73e91      5  add	r12, rsi
00c73e94      2  vextractps	dword ptr [r13], xmm5, 3
00c73e9b      4  add	r13, rsi
00c73e9e      3  vextractps	dword ptr [r14], xmm6, 3
00c73ea4     10  add	r14, rsi
00c73ea7      7  vextractps	dword ptr [r15], xmm7, 3
00c73ead      6  add	r15, rsi
00c73eb0      0  vperm2f128	ymm0, ymm0, ymm0, 1
00c73eb6     12  vperm2f128	ymm1, ymm1, ymm1, 1
00c73ebc      6  vperm2f128	ymm2, ymm2, ymm2, 1
00c73ec2     12  vperm2f128	ymm3, ymm3, ymm3, 1
00c73ec8      6  vperm2f128	ymm4, ymm4, ymm4, 1
00c73ece      3  vperm2f128	ymm5, ymm5, ymm5, 1
00c73ed4     10  vperm2f128	ymm6, ymm6, ymm6, 1
00c73eda      5  vperm2f128	ymm7, ymm7, ymm7, 1
00c73ee0      6  vextractps	dword ptr [r8], xmm0, 0
00c73ee6     16  add	r8, rsi
00c73ee9      3  vextractps	dword ptr [r9], xmm1, 0
00c73eef     14  add	r9, rsi
00c73ef2      0  vextractps	dword ptr [r10], xmm2, 0
00c73ef8     15  add	r10, rsi
00c73efb      1  vextractps	dword ptr [r11], xmm3, 0
00c73f01      9  add	r11, rsi
00c73f04      0  vextractps	dword ptr [r12], xmm4, 0
00c73f0b      3  add	r12, rsi
00c73f0e      0  vextractps	dword ptr [r13], xmm5, 0
00c73f15      8  add	r13, rsi
00c73f18      0  vextractps	dword ptr [r14], xmm6, 0
00c73f1e     11  add	r14, rsi
00c73f21      2  vextractps	dword ptr [r15], xmm7, 0
00c73f27     12  add	r15, rsi
00c73f2a      5  vextractps	dword ptr [r8], xmm0, 1
00c73f30     11  add	r8, rsi
00c73f33      2  vextractps	dword ptr [r9], xmm1, 1
00c73f39      3  add	r9, rsi
00c73f3c      3  vextractps	dword ptr [r10], xmm2, 1
00c73f42     10  add	r10, rsi
00c73f45      2  vextractps	dword ptr [r11], xmm3, 1
00c73f4b      5  add	r11, rsi
00c73f4e      5  vextractps	dword ptr [r12], xmm4, 1
00c73f55      9  add	r12, rsi
00c73f58      3  vextractps	dword ptr [r13], xmm5, 1
00c73f5f     11  add	r13, rsi
00c73f62      0  vextractps	dword ptr [r14], xmm6, 1
00c73f68      8  add	r14, rsi
00c73f6b      0  vextractps	dword ptr [r15], xmm7, 1
00c73f71      9  add	r15, rsi
00c73f74      5  vextractps	dword ptr [r8], xmm0, 2
00c73f7a     11  add	r8, rsi
00c73f7d      3  vextractps	dword ptr [r9], xmm1, 2
00c73f83     11  add	r9, rsi
00c73f86      3  vextractps	dword ptr [r10], xmm2, 2
00c73f8c      2  add	r10, rsi
00c73f8f      4  vextractps	dword ptr [r11], xmm3, 2
00c73f95      6  add	r11, rsi
00c73f98      3  vextractps	dword ptr [r12], xmm4, 2
00c73f9f      8  add	r12, rsi
00c73fa2      3  vextractps	dword ptr [r13], xmm5, 2
00c73fa9      4  add	r13, rsi
00c73fac      1  vextractps	dword ptr [r14], xmm6, 2
00c73fb2      7  add	r14, rsi
00c73fb5      0  vextractps	dword ptr [r15], xmm7, 2
00c73fbb      8  add	r15, rsi
00c73fbe      4  vextractps	dword ptr [r8], xmm0, 3
00c73fc4     13  add	r8, rsi
00c73fc7      1  vextractps	dword ptr [r9], xmm1, 3
00c73fcd      5  add	r9, rsi
00c73fd0      1  vextractps	dword ptr [r10], xmm2, 3
00c73fd6      7  add	r10, rsi
00c73fd9      1  vextractps	dword ptr [r11], xmm3, 3
00c73fdf     12  add	r11, rsi
00c73fe2      0  vextractps	dword ptr [r12], xmm4, 3
00c73fe9      7  add	r12, rsi
00c73fec      3  vextractps	dword ptr [r13], xmm5, 3
00c73ff3      5  add	r13, rsi
00c73ff6      1  vextractps	dword ptr [r14], xmm6, 3
00c73ffc      4  add	r14, rsi
00c73fff      1  vextractps	dword ptr [r15], xmm7, 3
00c74005      3  add	r15, rsi
00c74008      3  jmp	0xc7350a
00c7400d      3  ldmxcsr	dword ptr [rsp + 4]
00c74012     32  add	rsp, 8
00c74016      0  pop	r15
00c74018      0  pop	r14
00c7401a      0  pop	r13
00c7401c     12  pop	r12
00c7401e      0  pop	rbx
00c7401f      0  pop	rsi
00c74020      0  pop	rdi
00c74021     10  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
00c7402a      0  vmovaps	xmm14, xmmword ptr [rsp + 0x80]
00c74033      0  vmovaps	xmm13, xmmword ptr [rsp + 0x70]
00c74039      0  vmovaps	xmm12, xmmword ptr [rsp + 0x60]
00c7403f      6  vmovaps	xmm11, xmmword ptr [rsp + 0x50]
00c74045      0  vmovaps	xmm10, xmmword ptr [rsp + 0x40]
00c7404b      0  vmovaps	xmm9, xmmword ptr [rsp + 0x30]
00c74051      0  vmovaps	xmm8, xmmword ptr [rsp + 0x20]
00c74057      7  vmovaps	xmm7, xmmword ptr [rsp + 0x10]
00c7405d      0  vmovaps	xmm6, xmmword ptr [rsp]
00c74062      0  mov	rsp, rbp
00c74065      0  pop	rbp
00c74066     12  ret
