00c78a80      0  push	rbp
00c78a81      0  mov	rbp, rsp
00c78a84      0  and	rsp, 0xfffffffffffffff0
00c78a88      0  lea	rsp, [rsp - 0xa0]
00c78a90      0  vmovaps	xmmword ptr [rsp], xmm6
00c78a95     11  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c78a9b      0  vmovaps	xmmword ptr [rsp + 0x20], xmm8
00c78aa1      0  vmovaps	xmmword ptr [rsp + 0x30], xmm9
00c78aa7      0  vmovaps	xmmword ptr [rsp + 0x40], xmm10
00c78aad      0  vmovaps	xmmword ptr [rsp + 0x50], xmm11
00c78ab3      0  vmovaps	xmmword ptr [rsp + 0x60], xmm12
00c78ab9      0  vmovaps	xmmword ptr [rsp + 0x70], xmm13
00c78abf      0  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c78ac8      0  vmovaps	xmmword ptr [rsp + 0x90], xmm15
00c78ad1      0  push	rdi
00c78ad2      0  push	rsi
00c78ad3      0  mov	rdi, rcx
00c78ad6      0  push	rbx
00c78ad7      0  push	r12
00c78ad9      0  push	r13
00c78adb      0  push	r14
00c78add      0  push	r15
00c78adf      0  sub	rsp, 8
00c78ae3      0  stmxcsr	dword ptr [rsp + 4]
00c78ae8      1  mov	rax, 0x1fc0
00c78aef      0  mov	dword ptr [rsp], eax
00c78af2      0  ldmxcsr	dword ptr [rsp]
00c78af6      2  sub	rdi, 0x28
00c78afa      1  add	rdi, 0x28
00c78afe      0  mov	rax, qword ptr [rdi]
00c78b01      0  mov	r8, 0x1d
00c78b08      1  cmp	rax, 0
00c78b0c      0  cmovl	rax, r8
00c78b10      0  cmp	rax, 0x1d
00c78b14      0  cmovg	rax, r8
00c78b18      1  lea	r8, [rip + 0xb]
00c78b1f      0  movsxd	r9, dword ptr [r8 + rax*4]
00c78b23      1  lea	r8, [r8 + r9]
00c78b27      0  jmp	r8
00c78bd7     15  vmovaps	ymm12, ymmword ptr [rax]
00c78bdb    397  vmovaps	ymm13, ymmword ptr [rax + 0x20]
00c78be0    356  vmovaps	ymm14, ymmword ptr [rax + 0x40]
00c78be5    385  vbroadcastss	ymm15, dword ptr [rcx]
00c78bea     43  vfmadd231ps	ymm0, ymm12, ymm15
00c78bef    132  vfmadd231ps	ymm1, ymm13, ymm15
00c78bf4     47  vfmadd231ps	ymm2, ymm14, ymm15
00c78bf9    109  vbroadcastss	ymm15, dword ptr [rcx + 4]
00c78bff      6  vfmadd231ps	ymm3, ymm12, ymm15
00c78c04     64  vfmadd231ps	ymm4, ymm13, ymm15
00c78c09     26  vfmadd231ps	ymm5, ymm14, ymm15
00c78c0e     76  vbroadcastss	ymm15, dword ptr [rcx + 8]
00c78c14     14  vfmadd231ps	ymm6, ymm12, ymm15
00c78c19     55  vfmadd231ps	ymm7, ymm13, ymm15
00c78c1e     38  vfmadd231ps	ymm8, ymm14, ymm15
00c78c23     72  vbroadcastss	ymm15, dword ptr [rcx + 0xc]
00c78c29      2  vfmadd231ps	ymm9, ymm12, ymm15
00c78c2e     46  vfmadd231ps	ymm10, ymm13, ymm15
00c78c33     39  vfmadd231ps	ymm11, ymm14, ymm15
00c78c38     39  add	rcx, 0x10
00c78c3c      8  add	rax, 0x60
00c78c40     28  dec	rbx
00c78c43      0  jne	0xc78bd7
00c78c45      0  jmp	0xc78afa
00c795aa      2  mov	r8, qword ptr [rdi + 8]
00c795ae      0  mov	rsi, qword ptr [rdi + 0x10]
00c795b2      0  mov	rbx, qword ptr [rdi + 0x18]
00c795b6      0  lea	r9, [r8 + rbx]
00c795ba      0  lea	r10, [r8 + rbx*2]
00c795be      1  lea	r11, [r10 + rbx]
00c795c2      0  cmp	rsi, 4
00c795c6      0  jne	0xc79639
00c795c8      0  vmovups	ymmword ptr [r8], ymm0
00c795cd      0  add	r8, 0x20
00c795d1      0  vmovups	ymmword ptr [r8], ymm1
00c795d6      0  add	r8, 0x20
00c795da      0  vmovups	ymmword ptr [r8], ymm2
00c795df      0  add	r8, 0x20
00c795e3      0  vmovups	ymmword ptr [r9], ymm3
00c795e8      0  add	r9, 0x20
00c795ec      0  vmovups	ymmword ptr [r9], ymm4
00c795f1      0  add	r9, 0x20
00c795f5      0  vmovups	ymmword ptr [r9], ymm5
00c795fa      0  add	r9, 0x20
00c795fe      0  vmovups	ymmword ptr [r10], ymm6
00c79603      0  add	r10, 0x20
00c79607      0  vmovups	ymmword ptr [r10], ymm7
00c7960c      0  add	r10, 0x20
00c79610      0  vmovups	ymmword ptr [r10], ymm8
00c79615      1  add	r10, 0x20
00c79619      0  vmovups	ymmword ptr [r11], ymm9
00c7961e      0  add	r11, 0x20
00c79622      0  vmovups	ymmword ptr [r11], ymm10
00c79627      0  add	r11, 0x20
00c7962b      0  vmovups	ymmword ptr [r11], ymm11
00c79630      0  add	r11, 0x20
00c79634      0  jmp	0xc78afa
00c79639      0  vextractps	dword ptr [r8], xmm0, 0
00c7963f      2  add	r8, rsi
00c79642      0  vextractps	dword ptr [r8], xmm0, 1
00c79648      0  add	r8, rsi
00c7964b      0  vextractps	dword ptr [r8], xmm0, 2
00c79651      0  add	r8, rsi
00c79654      0  vextractps	dword ptr [r8], xmm0, 3
00c7965a      0  add	r8, rsi
00c7965d      0  vperm2f128	ymm0, ymm0, ymm0, 1
00c79663      0  vextractps	dword ptr [r8], xmm0, 0
00c79669      0  add	r8, rsi
00c7966c      0  vextractps	dword ptr [r8], xmm0, 1
00c79672      0  add	r8, rsi
00c79675      0  vextractps	dword ptr [r8], xmm0, 2
00c7967b      0  add	r8, rsi
00c7967e      0  vextractps	dword ptr [r8], xmm0, 3
00c79684      0  add	r8, rsi
00c79687      0  vextractps	dword ptr [r8], xmm1, 0
00c7968d      0  add	r8, rsi
00c79690      0  vextractps	dword ptr [r8], xmm1, 1
00c79696      1  add	r8, rsi
00c79699      0  vextractps	dword ptr [r8], xmm1, 2
00c7969f      0  add	r8, rsi
00c796a2      0  vextractps	dword ptr [r8], xmm1, 3
00c796a8      0  add	r8, rsi
00c796ab      0  vperm2f128	ymm1, ymm1, ymm1, 1
00c796b1      0  vextractps	dword ptr [r8], xmm1, 0
00c796b7      0  add	r8, rsi
00c796ba      0  vextractps	dword ptr [r8], xmm1, 1
00c796c0      0  add	r8, rsi
00c796c3      1  vextractps	dword ptr [r8], xmm1, 2
00c796c9      2  add	r8, rsi
00c796cc      0  vextractps	dword ptr [r8], xmm1, 3
00c796d2      1  add	r8, rsi
00c796d5      0  vextractps	dword ptr [r8], xmm2, 0
00c796db      0  add	r8, rsi
00c796de      0  vextractps	dword ptr [r8], xmm2, 1
00c796e4      0  add	r8, rsi
00c796e7      0  vextractps	dword ptr [r8], xmm2, 2
00c796ed      0  add	r8, rsi
00c796f0      0  vextractps	dword ptr [r8], xmm2, 3
00c796f6      0  add	r8, rsi
00c796f9      0  vperm2f128	ymm2, ymm2, ymm2, 1
00c796ff      0  vextractps	dword ptr [r8], xmm2, 0
00c79705      0  add	r8, rsi
00c79708      0  vextractps	dword ptr [r8], xmm2, 1
00c7970e      0  add	r8, rsi
00c79711      0  vextractps	dword ptr [r8], xmm2, 2
00c79717      0  add	r8, rsi
00c7971a      0  vextractps	dword ptr [r8], xmm2, 3
00c79720      0  add	r8, rsi
00c79723      0  vextractps	dword ptr [r9], xmm3, 0
00c79729      1  add	r9, rsi
00c7972c      0  vextractps	dword ptr [r9], xmm3, 1
00c79732      0  add	r9, rsi
00c79735      0  vextractps	dword ptr [r9], xmm3, 2
00c7973b      0  add	r9, rsi
00c7973e      0  vextractps	dword ptr [r9], xmm3, 3
00c79744      0  add	r9, rsi
00c79747      0  vperm2f128	ymm3, ymm3, ymm3, 1
00c7974d      0  vextractps	dword ptr [r9], xmm3, 0
00c79753      0  add	r9, rsi
00c79756      0  vextractps	dword ptr [r9], xmm3, 1
00c7975c      0  add	r9, rsi
00c7975f      0  vextractps	dword ptr [r9], xmm3, 2
00c79765      0  add	r9, rsi
00c79768      0  vextractps	dword ptr [r9], xmm3, 3
00c7976e      0  add	r9, rsi
00c79771      0  vextractps	dword ptr [r9], xmm4, 0
00c79777      1  add	r9, rsi
00c7977a      0  vextractps	dword ptr [r9], xmm4, 1
00c79780      0  add	r9, rsi
00c79783      0  vextractps	dword ptr [r9], xmm4, 2
00c79789      0  add	r9, rsi
00c7978c      0  vextractps	dword ptr [r9], xmm4, 3
00c79792      0  add	r9, rsi
00c79795      0  vperm2f128	ymm4, ymm4, ymm4, 1
00c7979b      0  vextractps	dword ptr [r9], xmm4, 0
00c797a1      0  add	r9, rsi
00c797a4      0  vextractps	dword ptr [r9], xmm4, 1
00c797aa      0  add	r9, rsi
00c797ad      0  vextractps	dword ptr [r9], xmm4, 2
00c797b3      0  add	r9, rsi
00c797b6      0  vextractps	dword ptr [r9], xmm4, 3
00c797bc      0  add	r9, rsi
00c797bf      0  vextractps	dword ptr [r9], xmm5, 0
00c797c5      0  add	r9, rsi
00c797c8      0  vextractps	dword ptr [r9], xmm5, 1
00c797ce      1  add	r9, rsi
00c797d1      0  vextractps	dword ptr [r9], xmm5, 2
00c797d7      1  add	r9, rsi
00c797da      0  vextractps	dword ptr [r9], xmm5, 3
00c797e0      0  add	r9, rsi
00c797e3      0  vperm2f128	ymm5, ymm5, ymm5, 1
00c797e9      0  vextractps	dword ptr [r9], xmm5, 0
00c797ef      0  add	r9, rsi
00c797f2      0  vextractps	dword ptr [r9], xmm5, 1
00c797f8      0  add	r9, rsi
00c797fb      0  vextractps	dword ptr [r9], xmm5, 2
00c79801      0  add	r9, rsi
00c79804      0  vextractps	dword ptr [r9], xmm5, 3
00c7980a      0  add	r9, rsi
00c7980d      0  vextractps	dword ptr [r10], xmm6, 0
00c79813      0  add	r10, rsi
00c79816      0  vextractps	dword ptr [r10], xmm6, 1
00c7981c      0  add	r10, rsi
00c7981f      0  vextractps	dword ptr [r10], xmm6, 2
00c79825      0  add	r10, rsi
00c79828      0  vextractps	dword ptr [r10], xmm6, 3
00c7982e      0  add	r10, rsi
00c79831      0  vperm2f128	ymm6, ymm6, ymm6, 1
00c79837      0  vextractps	dword ptr [r10], xmm6, 0
00c7983d      0  add	r10, rsi
00c79840      0  vextractps	dword ptr [r10], xmm6, 1
00c79846      0  add	r10, rsi
00c79849      0  vextractps	dword ptr [r10], xmm6, 2
00c7984f      0  add	r10, rsi
00c79852      0  vextractps	dword ptr [r10], xmm6, 3
00c79858      0  add	r10, rsi
00c7985b      0  vextractps	dword ptr [r10], xmm7, 0
00c79861      0  add	r10, rsi
00c79864      0  vextractps	dword ptr [r10], xmm7, 1
00c7986a      0  add	r10, rsi
00c7986d      0  vextractps	dword ptr [r10], xmm7, 2
00c79873      0  add	r10, rsi
00c79876      0  vextractps	dword ptr [r10], xmm7, 3
00c7987c      0  add	r10, rsi
00c7987f      0  vperm2f128	ymm7, ymm7, ymm7, 1
00c79885      0  vextractps	dword ptr [r10], xmm7, 0
00c7988b      1  add	r10, rsi
00c7988e      0  vextractps	dword ptr [r10], xmm7, 1
00c79894      0  add	r10, rsi
00c79897      0  vextractps	dword ptr [r10], xmm7, 2
00c7989d      0  add	r10, rsi
00c798a0      0  vextractps	dword ptr [r10], xmm7, 3
00c798a6      0  add	r10, rsi
00c798a9      0  vextractps	dword ptr [r10], xmm8, 0
00c798af      0  add	r10, rsi
00c798b2      0  vextractps	dword ptr [r10], xmm8, 1
00c798b8      0  add	r10, rsi
00c798bb      0  vextractps	dword ptr [r10], xmm8, 2
00c798c1      0  add	r10, rsi
00c798c4      0  vextractps	dword ptr [r10], xmm8, 3
00c798ca      0  add	r10, rsi
00c798cd      0  vperm2f128	ymm8, ymm8, ymm8, 1
00c798d3      0  vextractps	dword ptr [r10], xmm8, 0
00c798d9      0  add	r10, rsi
00c798dc      0  vextractps	dword ptr [r10], xmm8, 1
00c798e2      0  add	r10, rsi
00c798e5      0  vextractps	dword ptr [r10], xmm8, 2
00c798eb      1  add	r10, rsi
00c798ee      0  vextractps	dword ptr [r10], xmm8, 3
00c798f4      0  add	r10, rsi
00c798f7      0  vextractps	dword ptr [r11], xmm9, 0
00c798fd      0  add	r11, rsi
00c79900      0  vextractps	dword ptr [r11], xmm9, 1
00c79906      0  add	r11, rsi
00c79909      0  vextractps	dword ptr [r11], xmm9, 2
00c7990f      0  add	r11, rsi
00c79912      0  vextractps	dword ptr [r11], xmm9, 3
00c79918      0  add	r11, rsi
00c7991b      0  vperm2f128	ymm9, ymm9, ymm9, 1
00c79921      0  vextractps	dword ptr [r11], xmm9, 0
00c79927      1  add	r11, rsi
00c7992a      0  vextractps	dword ptr [r11], xmm9, 1
00c79930      0  add	r11, rsi
00c79933      0  vextractps	dword ptr [r11], xmm9, 2
00c79939      0  add	r11, rsi
00c7993c      0  vextractps	dword ptr [r11], xmm9, 3
00c79942      0  add	r11, rsi
00c79945      0  vextractps	dword ptr [r11], xmm10, 0
00c7994b      0  add	r11, rsi
00c7994e      0  vextractps	dword ptr [r11], xmm10, 1
00c79954      0  add	r11, rsi
00c79957      0  vextractps	dword ptr [r11], xmm10, 2
00c7995d      0  add	r11, rsi
00c79960      0  vextractps	dword ptr [r11], xmm10, 3
00c79966      1  add	r11, rsi
00c79969      0  vperm2f128	ymm10, ymm10, ymm10, 1
00c7996f      0  vextractps	dword ptr [r11], xmm10, 0
00c79975      0  add	r11, rsi
00c79978      0  vextractps	dword ptr [r11], xmm10, 1
00c7997e      1  add	r11, rsi
00c79981      0  vextractps	dword ptr [r11], xmm10, 2
00c79987      0  add	r11, rsi
00c7998a      0  vextractps	dword ptr [r11], xmm10, 3
00c79990      0  add	r11, rsi
00c79993      0  vextractps	dword ptr [r11], xmm11, 0
00c79999      0  add	r11, rsi
00c7999c      0  vextractps	dword ptr [r11], xmm11, 1
00c799a2      0  add	r11, rsi
00c799a5      0  vextractps	dword ptr [r11], xmm11, 2
00c799ab      0  add	r11, rsi
00c799ae      0  vextractps	dword ptr [r11], xmm11, 3
00c799b4      0  add	r11, rsi
00c799b7      0  vperm2f128	ymm11, ymm11, ymm11, 1
00c799bd      0  vextractps	dword ptr [r11], xmm11, 0
00c799c3      1  add	r11, rsi
00c799c6      0  vextractps	dword ptr [r11], xmm11, 1
00c799cc      0  add	r11, rsi
00c799cf      0  vextractps	dword ptr [r11], xmm11, 2
00c799d5      0  add	r11, rsi
00c799d8      0  vextractps	dword ptr [r11], xmm11, 3
00c799de      0  add	r11, rsi
00c799e1      0  jmp	0xc78afa
00c799eb      2  add	rsp, 8
00c799ef      0  pop	r15
00c799f1      0  pop	r14
00c799f3      0  pop	r13
00c799f5      0  pop	r12
00c799f7      0  pop	rbx
00c799f8      0  pop	rsi
00c799f9      0  pop	rdi
00c799fa      1  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
00c79a03      1  vmovaps	xmm14, xmmword ptr [rsp + 0x80]
00c79a0c      0  vmovaps	xmm13, xmmword ptr [rsp + 0x70]
00c79a12      0  vmovaps	xmm12, xmmword ptr [rsp + 0x60]
00c79a18      0  vmovaps	xmm11, xmmword ptr [rsp + 0x50]
00c79a1e      0  vmovaps	xmm10, xmmword ptr [rsp + 0x40]
00c79a24      0  vmovaps	xmm9, xmmword ptr [rsp + 0x30]
00c79a2a      0  vmovaps	xmm8, xmmword ptr [rsp + 0x20]
00c79a30      0  vmovaps	xmm7, xmmword ptr [rsp + 0x10]
00c79a36      0  vmovaps	xmm6, xmmword ptr [rsp]
00c79a3b      0  mov	rsp, rbp
00c79a3e      0  pop	rbp
00c79a3f      1  ret
