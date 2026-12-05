00c7c820      2  push	rbp
00c7c821      0  mov	rbp, rsp
00c7c824      0  and	rsp, 0xfffffffffffffff0
00c7c828      0  lea	rsp, [rsp - 0xa0]
00c7c830      0  vmovaps	xmmword ptr [rsp], xmm6
00c7c835      0  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c7c83b      0  vmovaps	xmmword ptr [rsp + 0x20], xmm8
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
00c7c896      1  sub	rdi, 0x28
00c7c89a      0  add	rdi, 0x28
00c7c89e      0  mov	rax, qword ptr [rdi]
00c7c8a1      0  mov	r8, 0x1d
00c7c8a8      0  cmp	rax, 0
00c7c8ac      0  cmovl	rax, r8
00c7c8b0      0  cmp	rax, 0x1d
00c7c8b4      0  cmovg	rax, r8
00c7c8b8      0  lea	r8, [rip + 0xb]
00c7c8bf      0  movsxd	r9, dword ptr [r8 + rax*4]
00c7c8c3      0  lea	r8, [r8 + r9]
00c7c8c7      0  jmp	r8
00c7c95d      1  jmp	0xc7c89a
00c7ca00      0  vbroadcastss	ymm15, dword ptr [rcx]
00c7ca05      1  vbroadcastss	ymm14, dword ptr [rcx + 4]
00c7ca0b      0  vmovaps	ymm8, ymmword ptr [rax]
00c7ca0f      2  vmovaps	ymm9, ymmword ptr [rax + 0x20]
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
00c7ca74      1  vmovaps	ymm13, ymmword ptr [rax + 0x160]
00c7ca7c      0  vfmadd231ps	ymm6, ymm15, ymm8
00c7ca81      0  vfmadd231ps	ymm7, ymm15, ymm9
00c7ca86      0  vfmadd231ps	ymm0, ymm14, ymm10
00c7ca8b      0  vfmadd231ps	ymm1, ymm14, ymm11
00c7ca90      0  vfmadd231ps	ymm2, ymm14, ymm12
00c7ca95      0  vfmadd231ps	ymm3, ymm14, ymm13
00c7ca9a      0  vmovaps	ymm8, ymmword ptr [rax + 0x180]
00c7caa2      0  vmovaps	ymm9, ymmword ptr [rax + 0x1a0]
00c7caaa      0  vmovaps	ymm10, ymmword ptr [rax + 0x1c0]
00c7cab2      1  vmovaps	ymm11, ymmword ptr [rax + 0x1e0]
00c7caba      1  vfmadd231ps	ymm4, ymm14, ymm8
00c7cabf      1  vfmadd231ps	ymm5, ymm14, ymm9
00c7cac4      0  vfmadd231ps	ymm6, ymm14, ymm10
00c7cac9      0  vfmadd231ps	ymm7, ymm14, ymm11
00c7cace      1  add	rcx, 8
00c7cad2      0  add	rax, 0x200
00c7cad8      0  sub	rbx, 2
00c7cadc      0  jne	0xc7ca00
00c7cae2      0  jmp	0xc7c89a
00c7d4c9      1  ldmxcsr	dword ptr [rsp + 4]
00c7d4ce      1  add	rsp, 8
00c7d4d2      0  pop	r15
00c7d4d4      0  pop	r14
00c7d4d6      0  pop	r13
00c7d4d8      0  pop	r12
00c7d4da      0  pop	rbx
00c7d4db      0  pop	rsi
00c7d4dc      0  pop	rdi
00c7d4dd      0  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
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
