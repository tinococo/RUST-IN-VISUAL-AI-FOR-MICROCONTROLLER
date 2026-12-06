00c7c820      2  push	rbp
00c7c821      0  mov	rbp, rsp
00c7c824      0  and	rsp, 0xfffffffffffffff0
00c7c828      0  lea	rsp, [rsp - 0xa0]
00c7c830      0  vmovaps	xmmword ptr [rsp], xmm6
00c7c835      2  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c7c83b      1  vmovaps	xmmword ptr [rsp + 0x20], xmm8
00c7c841      0  vmovaps	xmmword ptr [rsp + 0x30], xmm9
00c7c847      0  vmovaps	xmmword ptr [rsp + 0x40], xmm10
00c7c84d      0  vmovaps	xmmword ptr [rsp + 0x50], xmm11
00c7c853      0  vmovaps	xmmword ptr [rsp + 0x60], xmm12
00c7c859      0  vmovaps	xmmword ptr [rsp + 0x70], xmm13
00c7c85f      0  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c7c868      0  vmovaps	xmmword ptr [rsp + 0x90], xmm15
00c7c871      0  push	rdi
00c7c872      0  push	rsi
00c7c873      0  mov	rdi, rcx
00c7c876      0  push	rbx
00c7c877      0  push	r12
00c7c879      0  push	r13
00c7c87b      0  push	r14
00c7c87d      0  push	r15
00c7c87f      0  sub	rsp, 8
00c7c883      0  stmxcsr	dword ptr [rsp + 4]
00c7c888      0  mov	rax, 0x1fc0
00c7c88f      0  mov	dword ptr [rsp], eax
00c7c892      0  ldmxcsr	dword ptr [rsp]
00c7c896      0  sub	rdi, 0x28
00c7c89a      0  add	rdi, 0x28
00c7c89e      0  mov	rax, qword ptr [rdi]
00c7c8a1      1  mov	r8, 0x1d
00c7c8a8      0  cmp	rax, 0
00c7c8ac      0  cmovl	rax, r8
00c7c8b0      0  cmp	rax, 0x1d
00c7c8b4      0  cmovg	rax, r8
00c7c8b8      0  lea	r8, [rip + 0xb]
00c7c8bf      0  movsxd	r9, dword ptr [r8 + rax*4]
00c7c8c3      1  lea	r8, [r8 + r9]
00c7c8c7      0  jmp	r8
00c7c95a      1  vzeroall
00c7c95d      0  jmp	0xc7c89a
00c7c97e      1  je	0xc7ca00
00c7c984      0  vbroadcastss	ymm15, dword ptr [rcx]
00c7c989      0  vmovaps	ymm8, ymmword ptr [rax]
00c7c98d      0  vmovaps	ymm9, ymmword ptr [rax + 0x20]
00c7c992      0  vmovaps	ymm10, ymmword ptr [rax + 0x40]
00c7c997      0  vmovaps	ymm11, ymmword ptr [rax + 0x60]
00c7c99c      0  vfmadd231ps	ymm0, ymm8, ymm15
00c7c9a1      0  vfmadd231ps	ymm1, ymm9, ymm15
00c7c9a6      0  vmovaps	ymm12, ymmword ptr [rax + 0x80]
00c7c9ae      0  vmovaps	ymm13, ymmword ptr [rax + 0xa0]
00c7c9b6      0  vfmadd231ps	ymm2, ymm10, ymm15
00c7c9bb      0  vfmadd231ps	ymm3, ymm11, ymm15
00c7c9c0      0  vmovaps	ymm14, ymmword ptr [rax + 0xc0]
00c7c9c8      0  vmovaps	ymm11, ymmword ptr [rax + 0xe0]
00c7c9d0      0  vfmadd231ps	ymm4, ymm12, ymm15
00c7c9d5      0  vfmadd231ps	ymm5, ymm13, ymm15
00c7c9da      0  vfmadd231ps	ymm6, ymm14, ymm15
00c7c9df      0  vfmadd231ps	ymm7, ymm11, ymm15
00c7c9e4      0  add	rcx, 4
00c7c9e8      0  add	rax, 0x100
00c7c9ee      0  dec	rbx
00c7c9f1      0  je	0xc7c89a
00c7c9f7      0  nop	word ptr [rax + rax]
00c7ca00      0  vbroadcastss	ymm15, dword ptr [rcx]
00c7ca05      0  vbroadcastss	ymm14, dword ptr [rcx + 4]
00c7ca0b      0  vmovaps	ymm8, ymmword ptr [rax]
00c7ca0f      3  vmovaps	ymm9, ymmword ptr [rax + 0x20]
00c7ca14      0  vmovaps	ymm10, ymmword ptr [rax + 0x40]
00c7ca19      0  vmovaps	ymm11, ymmword ptr [rax + 0x60]
00c7ca1e      0  vmovaps	ymm12, ymmword ptr [rax + 0x80]
00c7ca26      0  vmovaps	ymm13, ymmword ptr [rax + 0xa0]
00c7ca2e      0  vfmadd231ps	ymm0, ymm15, ymm8
00c7ca33      0  vfmadd231ps	ymm1, ymm15, ymm9
00c7ca38      0  vfmadd231ps	ymm2, ymm15, ymm10
00c7ca3d      0  vfmadd231ps	ymm3, ymm15, ymm11
00c7ca42      0  vfmadd231ps	ymm4, ymm15, ymm12
00c7ca47      0  vfmadd231ps	ymm5, ymm15, ymm13
00c7ca4c      0  vmovaps	ymm8, ymmword ptr [rax + 0xc0]
00c7ca54      0  vmovaps	ymm9, ymmword ptr [rax + 0xe0]
00c7ca5c      0  vmovaps	ymm10, ymmword ptr [rax + 0x100]
00c7ca64      0  vmovaps	ymm11, ymmword ptr [rax + 0x120]
00c7ca6c      0  vmovaps	ymm12, ymmword ptr [rax + 0x140]
00c7ca74      0  vmovaps	ymm13, ymmword ptr [rax + 0x160]
00c7ca7c      0  vfmadd231ps	ymm6, ymm15, ymm8
00c7ca81      1  vfmadd231ps	ymm7, ymm15, ymm9
00c7ca86      0  vfmadd231ps	ymm0, ymm14, ymm10
00c7ca8b      1  vfmadd231ps	ymm1, ymm14, ymm11
00c7ca90      0  vfmadd231ps	ymm2, ymm14, ymm12
00c7ca95      0  vfmadd231ps	ymm3, ymm14, ymm13
00c7ca9a      0  vmovaps	ymm8, ymmword ptr [rax + 0x180]
00c7caa2      0  vmovaps	ymm9, ymmword ptr [rax + 0x1a0]
00c7caaa      0  vmovaps	ymm10, ymmword ptr [rax + 0x1c0]
00c7cab2      0  vmovaps	ymm11, ymmword ptr [rax + 0x1e0]
00c7caba      0  vfmadd231ps	ymm4, ymm14, ymm8
00c7cabf      1  vfmadd231ps	ymm5, ymm14, ymm9
00c7cac4      0  vfmadd231ps	ymm6, ymm14, ymm10
00c7cac9      0  vfmadd231ps	ymm7, ymm14, ymm11
00c7cace      0  add	rcx, 8
00c7cad2      0  add	rax, 0x200
00c7cad8      0  sub	rbx, 2
00c7cadc      0  jne	0xc7ca00
00c7cae2      0  jmp	0xc7c89a
00c7d1e6      1  mov	r8, qword ptr [rdi + 8]
00c7d1ea      0  mov	rsi, qword ptr [rdi + 0x10]
00c7d1ee      0  cmp	rsi, 4
00c7d1f2      0  jne	0xc7d234
00c7d1f4      0  vmovups	ymmword ptr [r8], ymm0
00c7d1f9      0  vmovups	ymmword ptr [r8 + 0x20], ymm1
00c7d1ff      0  vmovups	ymmword ptr [r8 + 0x40], ymm2
00c7d205      0  vmovups	ymmword ptr [r8 + 0x60], ymm3
00c7d20b      0  vmovups	ymmword ptr [r8 + 0x80], ymm4
00c7d214      0  vmovups	ymmword ptr [r8 + 0xa0], ymm5
00c7d21d      0  vmovups	ymmword ptr [r8 + 0xc0], ymm6
00c7d226      0  vmovups	ymmword ptr [r8 + 0xe0], ymm7
00c7d22f      0  jmp	0xc7c89a
00c7d234      0  movaps	xmm9, xmm0
00c7d238      0  vextractps	dword ptr [r8], xmm9, 0
00c7d23e      0  add	r8, rsi
00c7d241      0  vextractps	dword ptr [r8], xmm9, 1
00c7d247      0  add	r8, rsi
00c7d24a      0  vextractps	dword ptr [r8], xmm9, 2
00c7d250      0  add	r8, rsi
00c7d253      0  vextractps	dword ptr [r8], xmm9, 3
00c7d259      0  add	r8, rsi
00c7d25c      0  vperm2f128	ymm9, ymm0, ymm0, 1
00c7d262      0  vextractps	dword ptr [r8], xmm9, 0
00c7d268      0  add	r8, rsi
00c7d26b      0  vextractps	dword ptr [r8], xmm9, 1
00c7d271      0  add	r8, rsi
00c7d274      0  vextractps	dword ptr [r8], xmm9, 2
00c7d27a      0  add	r8, rsi
00c7d27d      0  vextractps	dword ptr [r8], xmm9, 3
00c7d283      0  add	r8, rsi
00c7d286      0  movaps	xmm9, xmm1
00c7d28a      0  vextractps	dword ptr [r8], xmm9, 0
00c7d290      0  add	r8, rsi
00c7d293      0  vextractps	dword ptr [r8], xmm9, 1
00c7d299      0  add	r8, rsi
00c7d29c      0  vextractps	dword ptr [r8], xmm9, 2
00c7d2a2      0  add	r8, rsi
00c7d2a5      0  vextractps	dword ptr [r8], xmm9, 3
00c7d2ab      0  add	r8, rsi
00c7d2ae      0  vperm2f128	ymm9, ymm1, ymm1, 1
00c7d2b4      0  vextractps	dword ptr [r8], xmm9, 0
00c7d2ba      0  add	r8, rsi
00c7d2bd      0  vextractps	dword ptr [r8], xmm9, 1
00c7d2c3      0  add	r8, rsi
00c7d2c6      0  vextractps	dword ptr [r8], xmm9, 2
00c7d2cc      0  add	r8, rsi
00c7d2cf      0  vextractps	dword ptr [r8], xmm9, 3
00c7d2d5      0  add	r8, rsi
00c7d2d8      0  movaps	xmm9, xmm2
00c7d2dc      0  vextractps	dword ptr [r8], xmm9, 0
00c7d2e2      0  add	r8, rsi
00c7d2e5      0  vextractps	dword ptr [r8], xmm9, 1
00c7d2eb      0  add	r8, rsi
00c7d2ee      0  vextractps	dword ptr [r8], xmm9, 2
00c7d2f4      0  add	r8, rsi
00c7d2f7      0  vextractps	dword ptr [r8], xmm9, 3
00c7d2fd      0  add	r8, rsi
00c7d300      0  vperm2f128	ymm9, ymm2, ymm2, 1
00c7d306      0  vextractps	dword ptr [r8], xmm9, 0
00c7d30c      0  add	r8, rsi
00c7d30f      0  vextractps	dword ptr [r8], xmm9, 1
00c7d315      0  add	r8, rsi
00c7d318      0  vextractps	dword ptr [r8], xmm9, 2
00c7d31e      0  add	r8, rsi
00c7d321      0  vextractps	dword ptr [r8], xmm9, 3
00c7d327      0  add	r8, rsi
00c7d32a      0  movaps	xmm9, xmm3
00c7d32e      0  vextractps	dword ptr [r8], xmm9, 0
00c7d334      0  add	r8, rsi
00c7d337      0  vextractps	dword ptr [r8], xmm9, 1
00c7d33d      0  add	r8, rsi
00c7d340      0  vextractps	dword ptr [r8], xmm9, 2
00c7d346      0  add	r8, rsi
00c7d349      0  vextractps	dword ptr [r8], xmm9, 3
00c7d34f      0  add	r8, rsi
00c7d352      0  vperm2f128	ymm9, ymm3, ymm3, 1
00c7d358      0  vextractps	dword ptr [r8], xmm9, 0
00c7d35e      0  add	r8, rsi
00c7d361      0  vextractps	dword ptr [r8], xmm9, 1
00c7d367      0  add	r8, rsi
00c7d36a      0  vextractps	dword ptr [r8], xmm9, 2
00c7d370      0  add	r8, rsi
00c7d373      0  vextractps	dword ptr [r8], xmm9, 3
00c7d379      0  add	r8, rsi
00c7d37c      0  movaps	xmm9, xmm4
00c7d380      0  vextractps	dword ptr [r8], xmm9, 0
00c7d386      0  add	r8, rsi
00c7d389      0  vextractps	dword ptr [r8], xmm9, 1
00c7d38f      0  add	r8, rsi
00c7d392      0  vextractps	dword ptr [r8], xmm9, 2
00c7d398      0  add	r8, rsi
00c7d39b      0  vextractps	dword ptr [r8], xmm9, 3
00c7d3a1      0  add	r8, rsi
00c7d3a4      0  vperm2f128	ymm9, ymm4, ymm4, 1
00c7d3aa      0  vextractps	dword ptr [r8], xmm9, 0
00c7d3b0      0  add	r8, rsi
00c7d3b3      0  vextractps	dword ptr [r8], xmm9, 1
00c7d3b9      0  add	r8, rsi
00c7d3bc      0  vextractps	dword ptr [r8], xmm9, 2
00c7d3c2      0  add	r8, rsi
00c7d3c5      0  vextractps	dword ptr [r8], xmm9, 3
00c7d3cb      0  add	r8, rsi
00c7d3ce      0  movaps	xmm9, xmm5
00c7d3d2      0  vextractps	dword ptr [r8], xmm9, 0
00c7d3d8      0  add	r8, rsi
00c7d3db      0  vextractps	dword ptr [r8], xmm9, 1
00c7d3e1      0  add	r8, rsi
00c7d3e4      0  vextractps	dword ptr [r8], xmm9, 2
00c7d3ea      0  add	r8, rsi
00c7d3ed      0  vextractps	dword ptr [r8], xmm9, 3
00c7d3f3      0  add	r8, rsi
00c7d3f6      0  vperm2f128	ymm9, ymm5, ymm5, 1
00c7d3fc      0  vextractps	dword ptr [r8], xmm9, 0
00c7d402      0  add	r8, rsi
00c7d405      0  vextractps	dword ptr [r8], xmm9, 1
00c7d40b      0  add	r8, rsi
00c7d40e      0  vextractps	dword ptr [r8], xmm9, 2
00c7d414      0  add	r8, rsi
00c7d417      0  vextractps	dword ptr [r8], xmm9, 3
00c7d41d      0  add	r8, rsi
00c7d420      0  movaps	xmm9, xmm6
00c7d424      0  vextractps	dword ptr [r8], xmm9, 0
00c7d42a      0  add	r8, rsi
00c7d42d      0  vextractps	dword ptr [r8], xmm9, 1
00c7d433      0  add	r8, rsi
00c7d436      0  vextractps	dword ptr [r8], xmm9, 2
00c7d43c      0  add	r8, rsi
00c7d43f      0  vextractps	dword ptr [r8], xmm9, 3
00c7d445      0  add	r8, rsi
00c7d448      0  vperm2f128	ymm9, ymm6, ymm6, 1
00c7d44e      0  vextractps	dword ptr [r8], xmm9, 0
00c7d454      0  add	r8, rsi
00c7d457      0  vextractps	dword ptr [r8], xmm9, 1
00c7d45d      0  add	r8, rsi
00c7d460      0  vextractps	dword ptr [r8], xmm9, 2
00c7d466      0  add	r8, rsi
00c7d469      0  vextractps	dword ptr [r8], xmm9, 3
00c7d46f      0  add	r8, rsi
00c7d472      0  movaps	xmm9, xmm7
00c7d476      0  vextractps	dword ptr [r8], xmm9, 0
00c7d47c      0  add	r8, rsi
00c7d47f      0  vextractps	dword ptr [r8], xmm9, 1
00c7d485      0  add	r8, rsi
00c7d488      0  vextractps	dword ptr [r8], xmm9, 2
00c7d48e      0  add	r8, rsi
00c7d491      0  vextractps	dword ptr [r8], xmm9, 3
00c7d497      0  add	r8, rsi
00c7d49a      0  vperm2f128	ymm9, ymm7, ymm7, 1
00c7d4a0      0  vextractps	dword ptr [r8], xmm9, 0
00c7d4a6      0  add	r8, rsi
00c7d4a9      0  vextractps	dword ptr [r8], xmm9, 1
00c7d4af      0  add	r8, rsi
00c7d4b2      0  vextractps	dword ptr [r8], xmm9, 2
00c7d4b8      0  add	r8, rsi
00c7d4bb      0  vextractps	dword ptr [r8], xmm9, 3
00c7d4c1      0  add	r8, rsi
00c7d4c4      0  jmp	0xc7c89a
00c7d4dd      1  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
00c7d4e6      0  vmovaps	xmm14, xmmword ptr [rsp + 0x80]
00c7d4ef      0  vmovaps	xmm13, xmmword ptr [rsp + 0x70]
00c7d4f5      0  vmovaps	xmm12, xmmword ptr [rsp + 0x60]
00c7d4fb      0  vmovaps	xmm11, xmmword ptr [rsp + 0x50]
00c7d501      0  vmovaps	xmm10, xmmword ptr [rsp + 0x40]
00c7d507      0  vmovaps	xmm9, xmmword ptr [rsp + 0x30]
00c7d50d      0  vmovaps	xmm8, xmmword ptr [rsp + 0x20]
00c7d513      0  vmovaps	xmm7, xmmword ptr [rsp + 0x10]
00c7d519      0  vmovaps	xmm6, xmmword ptr [rsp]
00c7d51e      0  mov	rsp, rbp
00c7d521      0  pop	rbp
00c7d522      0  ret
