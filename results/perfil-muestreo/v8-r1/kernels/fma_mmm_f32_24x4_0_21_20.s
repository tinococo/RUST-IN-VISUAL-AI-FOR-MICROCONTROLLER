00c78a80      0  push	rbp
00c78a81      0  mov	rbp, rsp
00c78a84      0  and	rsp, 0xfffffffffffffff0
00c78a88      0  lea	rsp, [rsp - 0xa0]
00c78a90      0  vmovaps	xmmword ptr [rsp], xmm6
00c78a95    243  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c78a9b      1  vmovaps	xmmword ptr [rsp + 0x20], xmm8
00c78aa1      8  vmovaps	xmmword ptr [rsp + 0x30], xmm9
00c78aa7      0  vmovaps	xmmword ptr [rsp + 0x40], xmm10
00c78aad      0  vmovaps	xmmword ptr [rsp + 0x50], xmm11
00c78ab3      1  vmovaps	xmmword ptr [rsp + 0x60], xmm12
00c78ab9      0  vmovaps	xmmword ptr [rsp + 0x70], xmm13
00c78abf      2  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c78ac8      0  vmovaps	xmmword ptr [rsp + 0x90], xmm15
00c78ad1      0  push	rdi
00c78ad2      6  push	rsi
00c78ad3      0  mov	rdi, rcx
00c78ad6      0  push	rbx
00c78ad7      1  push	r12
00c78ad9      0  push	r13
00c78adb      2  push	r14
00c78add      0  push	r15
00c78adf      0  sub	rsp, 8
00c78ae3      6  stmxcsr	dword ptr [rsp + 4]
00c78ae8      1  mov	rax, 0x1fc0
00c78aef      0  mov	dword ptr [rsp], eax
00c78af2      0  ldmxcsr	dword ptr [rsp]
00c78af6     18  sub	rdi, 0x28
00c78afa     13  add	rdi, 0x28
00c78afe      0  mov	rax, qword ptr [rdi]
00c78b01      2  mov	r8, 0x1d
00c78b08      6  cmp	rax, 0
00c78b0c      7  cmovl	rax, r8
00c78b10      1  cmp	rax, 0x1d
00c78b14      5  cmovg	rax, r8
00c78b18      6  lea	r8, [rip + 0xb]
00c78b1f      7  movsxd	r9, dword ptr [r8 + rax*4]
00c78b23     17  lea	r8, [r8 + r9]
00c78b27      8  jmp	r8
00c78bb5      3  jmp	0xc799e6
00c78bba      3  vzeroall
00c78bbd     10  jmp	0xc78afa
00c78bc2      1  mov	rcx, qword ptr [rdi + 0x18]
00c78bc6      3  mov	rax, qword ptr [rdi + 0x10]
00c78bca      0  mov	rbx, qword ptr [rdi + 8]
00c78bce      0  test	rbx, rbx
00c78bd1      0  je	0xc78afa
00c78bd7     62  vmovaps	ymm12, ymmword ptr [rax]
00c78bdb    540  vmovaps	ymm13, ymmword ptr [rax + 0x20]
00c78be0    468  vmovaps	ymm14, ymmword ptr [rax + 0x40]
00c78be5    538  vbroadcastss	ymm15, dword ptr [rcx]
00c78bea    134  vfmadd231ps	ymm0, ymm12, ymm15
00c78bef    276  vfmadd231ps	ymm1, ymm13, ymm15
00c78bf4    116  vfmadd231ps	ymm2, ymm14, ymm15
00c78bf9    236  vbroadcastss	ymm15, dword ptr [rcx + 4]
00c78bff     16  vfmadd231ps	ymm3, ymm12, ymm15
00c78c04    129  vfmadd231ps	ymm4, ymm13, ymm15
00c78c09     75  vfmadd231ps	ymm5, ymm14, ymm15
00c78c0e    187  vbroadcastss	ymm15, dword ptr [rcx + 8]
00c78c14     32  vfmadd231ps	ymm6, ymm12, ymm15
00c78c19    111  vfmadd231ps	ymm7, ymm13, ymm15
00c78c1e    118  vfmadd231ps	ymm8, ymm14, ymm15
00c78c23    145  vbroadcastss	ymm15, dword ptr [rcx + 0xc]
00c78c29      8  vfmadd231ps	ymm9, ymm12, ymm15
00c78c2e    108  vfmadd231ps	ymm10, ymm13, ymm15
00c78c33     86  vfmadd231ps	ymm11, ymm14, ymm15
00c78c38     99  add	rcx, 0x10
00c78c3c     28  add	rax, 0x60
00c78c40     57  dec	rbx
00c78c43      0  jne	0xc78bd7
00c78c45      1  jmp	0xc78afa
00c78f3b      1  mov	rax, qword ptr [rdi + 8]
00c78f3f      0  vmovups	ymm12, ymmword ptr [rax]
00c78f43      0  vmovups	ymm13, ymmword ptr [rax + 0x20]
00c78f48      0  vmovups	ymm14, ymmword ptr [rax + 0x40]
00c78f4d      0  vaddps	ymm0, ymm12, ymm0
00c78f51      0  vaddps	ymm1, ymm13, ymm1
00c78f55      0  vaddps	ymm2, ymm14, ymm2
00c78f59      0  vaddps	ymm3, ymm12, ymm3
00c78f5d      0  vaddps	ymm4, ymm13, ymm4
00c78f61      0  vaddps	ymm5, ymm14, ymm5
00c78f65      1  vaddps	ymm6, ymm12, ymm6
00c78f69      0  vaddps	ymm7, ymm13, ymm7
00c78f6d      0  vaddps	ymm8, ymm14, ymm8
00c78f72      0  vaddps	ymm9, ymm12, ymm9
00c78f77      0  vaddps	ymm10, ymm13, ymm10
00c78f7c      0  vaddps	ymm11, ymm14, ymm11
00c78f81      0  jmp	0xc78afa
00c79131      1  mov	rax, qword ptr [rdi + 8]
00c79135      0  vbroadcastss	ymm12, dword ptr [rax]
00c7913a      0  add	rax, 4
00c7913e      0  vaddps	ymm0, ymm12, ymm0
00c79142      0  vaddps	ymm1, ymm12, ymm1
00c79146      0  vaddps	ymm2, ymm12, ymm2
00c7914a      0  vbroadcastss	ymm12, dword ptr [rax]
00c7914f      0  add	rax, 4
00c79153      0  vaddps	ymm3, ymm12, ymm3
00c79157      0  vaddps	ymm4, ymm12, ymm4
00c7915b      0  vaddps	ymm5, ymm12, ymm5
00c7915f      0  vbroadcastss	ymm12, dword ptr [rax]
00c79164      0  add	rax, 4
00c79168      0  vaddps	ymm6, ymm12, ymm6
00c7916c      0  vaddps	ymm7, ymm12, ymm7
00c79170      0  vaddps	ymm8, ymm12, ymm8
00c79175      0  vbroadcastss	ymm12, dword ptr [rax]
00c7917a      0  add	rax, 4
00c7917e      0  vaddps	ymm9, ymm12, ymm9
00c79183      0  vaddps	ymm10, ymm12, ymm10
00c79188      1  vaddps	ymm11, ymm12, ymm11
00c7918d      0  jmp	0xc78afa
00c79325      2  mov	r8, qword ptr [rdi + 8]
00c79329      0  mov	rsi, qword ptr [rdi + 0x10]
00c7932d      0  mov	rbx, qword ptr [rdi + 0x18]
00c79331      0  cmp	rsi, 4
00c79335      0  jne	0xc793f8
00c7933b      0  lea	r9, [r8 + rbx]
00c7933f      1  lea	r10, [r9 + rbx]
00c79343      0  lea	r11, [r10 + rbx]
00c79347      0  lea	r12, [r11 + rbx]
00c7934b      1  vmovups	ymm12, ymmword ptr [r8]
00c79350      0  add	r8, 0x20
00c79354      0  vaddps	ymm0, ymm0, ymm12
00c79359      1  vmovups	ymm12, ymmword ptr [r8]
00c7935e      0  add	r8, 0x20
00c79362      0  vaddps	ymm1, ymm1, ymm12
00c79367      0  vmovups	ymm12, ymmword ptr [r8]
00c7936c      0  add	r8, 0x20
00c79370      0  vaddps	ymm2, ymm2, ymm12
00c79375      0  vmovups	ymm12, ymmword ptr [r9]
00c7937a      0  add	r9, 0x20
00c7937e      0  vaddps	ymm3, ymm3, ymm12
00c79383      0  vmovups	ymm12, ymmword ptr [r9]
00c79388      0  add	r9, 0x20
00c7938c      0  vaddps	ymm4, ymm4, ymm12
00c79391      0  vmovups	ymm12, ymmword ptr [r9]
00c79396      0  add	r9, 0x20
00c7939a      0  vaddps	ymm5, ymm5, ymm12
00c7939f      1  vmovups	ymm12, ymmword ptr [r10]
00c793a4      0  add	r10, 0x20
00c793a8      0  vaddps	ymm6, ymm6, ymm12
00c793ad      0  vmovups	ymm12, ymmword ptr [r10]
00c793b2      0  add	r10, 0x20
00c793b6      0  vaddps	ymm7, ymm7, ymm12
00c793bb      0  vmovups	ymm12, ymmword ptr [r10]
00c793c0      0  add	r10, 0x20
00c793c4      0  vaddps	ymm8, ymm8, ymm12
00c793c9      1  vmovups	ymm12, ymmword ptr [r11]
00c793ce      0  add	r11, 0x20
00c793d2      0  vaddps	ymm9, ymm9, ymm12
00c793d7      0  vmovups	ymm12, ymmword ptr [r11]
00c793dc      0  add	r11, 0x20
00c793e0      0  vaddps	ymm10, ymm10, ymm12
00c793e5      2  vmovups	ymm12, ymmword ptr [r11]
00c793ea      0  add	r11, 0x20
00c793ee      0  vaddps	ymm11, ymm11, ymm12
00c793f3      0  jmp	0xc78afa
00c793f8      0  mov	eax, 0
00c793fd      0  pinsrd	xmm14, eax, 0
00c79404    393  add	eax, esi
00c79406      0  pinsrd	xmm14, eax, 1
00c7940d      8  add	eax, esi
00c7940f      0  pinsrd	xmm14, eax, 2
00c79416      0  add	eax, esi
00c79418      0  pinsrd	xmm14, eax, 3
00c7941f      0  add	eax, esi
00c79421      0  pinsrd	xmm15, eax, 0
00c79428      6  add	eax, esi
00c7942a      0  pinsrd	xmm15, eax, 1
00c79431      0  add	eax, esi
00c79433      0  pinsrd	xmm15, eax, 2
00c7943a      0  add	eax, esi
00c7943c      9  pinsrd	xmm15, eax, 3
00c79443      0  add	eax, esi
00c79445      0  vperm2f128	ymm14, ymm14, ymm15, 0x20
00c7944b    359  lea	r9, [r8 + rsi*8]
00c7944f      0  lea	r10, [r9 + rsi*8]
00c79453      3  vpcmpeqd	ymm15, ymm15, ymm15
00c79458      0  vgatherdps	ymm12, ymmword ptr [r8 + ymm14], ymm15
00c7945e     82  add	r8, rbx
00c79461      0  vaddps	ymm0, ymm0, ymm12
00c79466      0  vpcmpeqd	ymm15, ymm15, ymm15
00c7946b      0  vgatherdps	ymm12, ymmword ptr [r9 + ymm14], ymm15
00c79471      5  add	r9, rbx
00c79474      0  vaddps	ymm1, ymm1, ymm12
00c79479      1  vpcmpeqd	ymm15, ymm15, ymm15
00c7947e      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c79484      7  add	r10, rbx
00c79487      0  vaddps	ymm2, ymm2, ymm12
00c7948c      3  vpcmpeqd	ymm15, ymm15, ymm15
00c79491      0  vgatherdps	ymm12, ymmword ptr [r8 + ymm14], ymm15
00c79497      7  add	r8, rbx
00c7949a      0  vaddps	ymm3, ymm3, ymm12
00c7949f      1  vpcmpeqd	ymm15, ymm15, ymm15
00c794a4      0  vgatherdps	ymm12, ymmword ptr [r9 + ymm14], ymm15
00c794aa      2  add	r9, rbx
00c794ad      0  vaddps	ymm4, ymm4, ymm12
00c794b2      6  vpcmpeqd	ymm15, ymm15, ymm15
00c794b7      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c794bd      8  add	r10, rbx
00c794c0      0  vaddps	ymm5, ymm5, ymm12
00c794c5      0  vpcmpeqd	ymm15, ymm15, ymm15
00c794ca      0  vgatherdps	ymm12, ymmword ptr [r8 + ymm14], ymm15
00c794d0      6  add	r8, rbx
00c794d3      0  vaddps	ymm6, ymm6, ymm12
00c794d8      2  vpcmpeqd	ymm15, ymm15, ymm15
00c794dd      0  vgatherdps	ymm12, ymmword ptr [r9 + ymm14], ymm15
00c794e3      6  add	r9, rbx
00c794e6      0  vaddps	ymm7, ymm7, ymm12
00c794eb      4  vpcmpeqd	ymm15, ymm15, ymm15
00c794f0      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c794f6      3  add	r10, rbx
00c794f9      0  vaddps	ymm8, ymm8, ymm12
00c794fe      0  vpcmpeqd	ymm15, ymm15, ymm15
00c79503      0  vgatherdps	ymm12, ymmword ptr [r8 + ymm14], ymm15
00c79509      4  add	r8, rbx
00c7950c      0  vaddps	ymm9, ymm9, ymm12
00c79511      3  vpcmpeqd	ymm15, ymm15, ymm15
00c79516      0  vgatherdps	ymm12, ymmword ptr [r9 + ymm14], ymm15
00c7951c      6  add	r9, rbx
00c7951f      0  vaddps	ymm10, ymm10, ymm12
00c79524      2  vpcmpeqd	ymm15, ymm15, ymm15
00c79529      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c7952f      2  add	r10, rbx
00c79532      0  vaddps	ymm11, ymm11, ymm12
00c79537      2  jmp	0xc78afa
00c795aa      2  mov	r8, qword ptr [rdi + 8]
00c795ae      1  mov	rsi, qword ptr [rdi + 0x10]
00c795b2      0  mov	rbx, qword ptr [rdi + 0x18]
00c795b6      0  lea	r9, [r8 + rbx]
00c795ba      1  lea	r10, [r8 + rbx*2]
00c795be      3  lea	r11, [r10 + rbx]
00c795c2      0  cmp	rsi, 4
00c795c6      0  jne	0xc79639
00c795c8      0  vmovups	ymmword ptr [r8], ymm0
00c795cd      0  add	r8, 0x20
00c795d1      0  vmovups	ymmword ptr [r8], ymm1
00c795d6      0  add	r8, 0x20
00c795da      0  vmovups	ymmword ptr [r8], ymm2
00c795df      1  add	r8, 0x20
00c795e3      0  vmovups	ymmword ptr [r9], ymm3
00c795e8      0  add	r9, 0x20
00c795ec      0  vmovups	ymmword ptr [r9], ymm4
00c795f1      0  add	r9, 0x20
00c795f5      0  vmovups	ymmword ptr [r9], ymm5
00c795fa      0  add	r9, 0x20
00c795fe      0  vmovups	ymmword ptr [r10], ymm6
00c79603      2  add	r10, 0x20
00c79607      0  vmovups	ymmword ptr [r10], ymm7
00c7960c      0  add	r10, 0x20
00c79610      0  vmovups	ymmword ptr [r10], ymm8
00c79615      0  add	r10, 0x20
00c79619      0  vmovups	ymmword ptr [r11], ymm9
00c7961e      0  add	r11, 0x20
00c79622      0  vmovups	ymmword ptr [r11], ymm10
00c79627      1  add	r11, 0x20
00c7962b      0  vmovups	ymmword ptr [r11], ymm11
00c79630      0  add	r11, 0x20
00c79634      0  jmp	0xc78afa
00c79639      0  vextractps	dword ptr [r8], xmm0, 0
00c7963f      0  add	r8, rsi
00c79642      0  vextractps	dword ptr [r8], xmm0, 1
00c79648      0  add	r8, rsi
00c7964b      0  vextractps	dword ptr [r8], xmm0, 2
00c79651      1  add	r8, rsi
00c79654      2  vextractps	dword ptr [r8], xmm0, 3
00c7965a      0  add	r8, rsi
00c7965d      0  vperm2f128	ymm0, ymm0, ymm0, 1
00c79663      0  vextractps	dword ptr [r8], xmm0, 0
00c79669      2  add	r8, rsi
00c7966c      0  vextractps	dword ptr [r8], xmm0, 1
00c79672      1  add	r8, rsi
00c79675      0  vextractps	dword ptr [r8], xmm0, 2
00c7967b      1  add	r8, rsi
00c7967e      2  vextractps	dword ptr [r8], xmm0, 3
00c79684      1  add	r8, rsi
00c79687      0  vextractps	dword ptr [r8], xmm1, 0
00c7968d      0  add	r8, rsi
00c79690      1  vextractps	dword ptr [r8], xmm1, 1
00c79696      5  add	r8, rsi
00c79699      0  vextractps	dword ptr [r8], xmm1, 2
00c7969f      0  add	r8, rsi
00c796a2      0  vextractps	dword ptr [r8], xmm1, 3
00c796a8      0  add	r8, rsi
00c796ab      0  vperm2f128	ymm1, ymm1, ymm1, 1
00c796b1      2  vextractps	dword ptr [r8], xmm1, 0
00c796b7      7  add	r8, rsi
00c796ba      1  vextractps	dword ptr [r8], xmm1, 1
00c796c0      1  add	r8, rsi
00c796c3      0  vextractps	dword ptr [r8], xmm1, 2
00c796c9      3  add	r8, rsi
00c796cc      0  vextractps	dword ptr [r8], xmm1, 3
00c796d2      1  add	r8, rsi
00c796d5      0  vextractps	dword ptr [r8], xmm2, 0
00c796db      3  add	r8, rsi
00c796de      1  vextractps	dword ptr [r8], xmm2, 1
00c796e4      3  add	r8, rsi
00c796e7      2  vextractps	dword ptr [r8], xmm2, 2
00c796ed      1  add	r8, rsi
00c796f0      0  vextractps	dword ptr [r8], xmm2, 3
00c796f6      1  add	r8, rsi
00c796f9      4  vperm2f128	ymm2, ymm2, ymm2, 1
00c796ff      0  vextractps	dword ptr [r8], xmm2, 0
00c79705      1  add	r8, rsi
00c79708      0  vextractps	dword ptr [r8], xmm2, 1
00c7970e      0  add	r8, rsi
00c79711      0  vextractps	dword ptr [r8], xmm2, 2
00c79717      1  add	r8, rsi
00c7971a      0  vextractps	dword ptr [r8], xmm2, 3
00c79720      2  add	r8, rsi
00c79723      0  vextractps	dword ptr [r9], xmm3, 0
00c79729      0  add	r9, rsi
00c7972c      0  vextractps	dword ptr [r9], xmm3, 1
00c79732      0  add	r9, rsi
00c79735      0  vextractps	dword ptr [r9], xmm3, 2
00c7973b      2  add	r9, rsi
00c7973e      0  vextractps	dword ptr [r9], xmm3, 3
00c79744      1  add	r9, rsi
00c79747      0  vperm2f128	ymm3, ymm3, ymm3, 1
00c7974d      0  vextractps	dword ptr [r9], xmm3, 0
00c79753      6  add	r9, rsi
00c79756      0  vextractps	dword ptr [r9], xmm3, 1
00c7975c      0  add	r9, rsi
00c7975f      0  vextractps	dword ptr [r9], xmm3, 2
00c79765      1  add	r9, rsi
00c79768      0  vextractps	dword ptr [r9], xmm3, 3
00c7976e      2  add	r9, rsi
00c79771      0  vextractps	dword ptr [r9], xmm4, 0
00c79777      4  add	r9, rsi
00c7977a      0  vextractps	dword ptr [r9], xmm4, 1
00c79780      4  add	r9, rsi
00c79783      1  vextractps	dword ptr [r9], xmm4, 2
00c79789      3  add	r9, rsi
00c7978c      0  vextractps	dword ptr [r9], xmm4, 3
00c79792      1  add	r9, rsi
00c79795      1  vperm2f128	ymm4, ymm4, ymm4, 1
00c7979b      0  vextractps	dword ptr [r9], xmm4, 0
00c797a1      6  add	r9, rsi
00c797a4      0  vextractps	dword ptr [r9], xmm4, 1
00c797aa      2  add	r9, rsi
00c797ad      0  vextractps	dword ptr [r9], xmm4, 2
00c797b3      5  add	r9, rsi
00c797b6      0  vextractps	dword ptr [r9], xmm4, 3
00c797bc      1  add	r9, rsi
00c797bf      0  vextractps	dword ptr [r9], xmm5, 0
00c797c5      1  add	r9, rsi
00c797c8      0  vextractps	dword ptr [r9], xmm5, 1
00c797ce      0  add	r9, rsi
00c797d1      1  vextractps	dword ptr [r9], xmm5, 2
00c797d7      3  add	r9, rsi
00c797da      1  vextractps	dword ptr [r9], xmm5, 3
00c797e0      1  add	r9, rsi
00c797e3      2  vperm2f128	ymm5, ymm5, ymm5, 1
00c797e9      0  vextractps	dword ptr [r9], xmm5, 0
00c797ef      5  add	r9, rsi
00c797f2      0  vextractps	dword ptr [r9], xmm5, 1
00c797f8      3  add	r9, rsi
00c797fb      0  vextractps	dword ptr [r9], xmm5, 2
00c79801      0  add	r9, rsi
00c79804      0  vextractps	dword ptr [r9], xmm5, 3
00c7980a      1  add	r9, rsi
00c7980d      0  vextractps	dword ptr [r10], xmm6, 0
00c79813      3  add	r10, rsi
00c79816      1  vextractps	dword ptr [r10], xmm6, 1
00c7981c      2  add	r10, rsi
00c7981f      2  vextractps	dword ptr [r10], xmm6, 2
00c79825      3  add	r10, rsi
00c79828      2  vextractps	dword ptr [r10], xmm6, 3
00c7982e      0  add	r10, rsi
00c79831      7  vperm2f128	ymm6, ymm6, ymm6, 1
00c79837      1  vextractps	dword ptr [r10], xmm6, 0
00c7983d      2  add	r10, rsi
00c79840      0  vextractps	dword ptr [r10], xmm6, 1
00c79846      2  add	r10, rsi
00c79849      0  vextractps	dword ptr [r10], xmm6, 2
00c7984f      3  add	r10, rsi
00c79852      0  vextractps	dword ptr [r10], xmm6, 3
00c79858      1  add	r10, rsi
00c7985b      0  vextractps	dword ptr [r10], xmm7, 0
00c79861      0  add	r10, rsi
00c79864      4  vextractps	dword ptr [r10], xmm7, 1
00c7986a      1  add	r10, rsi
00c7986d      0  vextractps	dword ptr [r10], xmm7, 2
00c79873      2  add	r10, rsi
00c79876      0  vextractps	dword ptr [r10], xmm7, 3
00c7987c      4  add	r10, rsi
00c7987f      0  vperm2f128	ymm7, ymm7, ymm7, 1
00c79885      1  vextractps	dword ptr [r10], xmm7, 0
00c7988b      4  add	r10, rsi
00c7988e      0  vextractps	dword ptr [r10], xmm7, 1
00c79894      4  add	r10, rsi
00c79897      0  vextractps	dword ptr [r10], xmm7, 2
00c7989d      0  add	r10, rsi
00c798a0      0  vextractps	dword ptr [r10], xmm7, 3
00c798a6      4  add	r10, rsi
00c798a9      0  vextractps	dword ptr [r10], xmm8, 0
00c798af      1  add	r10, rsi
00c798b2      0  vextractps	dword ptr [r10], xmm8, 1
00c798b8      2  add	r10, rsi
00c798bb      1  vextractps	dword ptr [r10], xmm8, 2
00c798c1      1  add	r10, rsi
00c798c4      0  vextractps	dword ptr [r10], xmm8, 3
00c798ca      2  add	r10, rsi
00c798cd      1  vperm2f128	ymm8, ymm8, ymm8, 1
00c798d3      0  vextractps	dword ptr [r10], xmm8, 0
00c798d9     10  add	r10, rsi
00c798dc      0  vextractps	dword ptr [r10], xmm8, 1
00c798e2      2  add	r10, rsi
00c798e5      0  vextractps	dword ptr [r10], xmm8, 2
00c798eb      7  add	r10, rsi
00c798ee      1  vextractps	dword ptr [r10], xmm8, 3
00c798f4      1  add	r10, rsi
00c798f7      0  vextractps	dword ptr [r11], xmm9, 0
00c798fd      1  add	r11, rsi
00c79900      0  vextractps	dword ptr [r11], xmm9, 1
00c79906      1  add	r11, rsi
00c79909      1  vextractps	dword ptr [r11], xmm9, 2
00c7990f      2  add	r11, rsi
00c79912      1  vextractps	dword ptr [r11], xmm9, 3
00c79918      2  add	r11, rsi
00c7991b      3  vperm2f128	ymm9, ymm9, ymm9, 1
00c79921      0  vextractps	dword ptr [r11], xmm9, 0
00c79927      3  add	r11, rsi
00c7992a      0  vextractps	dword ptr [r11], xmm9, 1
00c79930      1  add	r11, rsi
00c79933      0  vextractps	dword ptr [r11], xmm9, 2
00c79939      3  add	r11, rsi
00c7993c      1  vextractps	dword ptr [r11], xmm9, 3
00c79942      0  add	r11, rsi
00c79945      0  vextractps	dword ptr [r11], xmm10, 0
00c7994b      2  add	r11, rsi
00c7994e      4  vextractps	dword ptr [r11], xmm10, 1
00c79954      3  add	r11, rsi
00c79957      0  vextractps	dword ptr [r11], xmm10, 2
00c7995d      2  add	r11, rsi
00c79960      0  vextractps	dword ptr [r11], xmm10, 3
00c79966      5  add	r11, rsi
00c79969      1  vperm2f128	ymm10, ymm10, ymm10, 1
00c7996f      0  vextractps	dword ptr [r11], xmm10, 0
00c79975      8  add	r11, rsi
00c79978      0  vextractps	dword ptr [r11], xmm10, 1
00c7997e      7  add	r11, rsi
00c79981      1  vextractps	dword ptr [r11], xmm10, 2
00c79987      1  add	r11, rsi
00c7998a      0  vextractps	dword ptr [r11], xmm10, 3
00c79990      2  add	r11, rsi
00c79993      1  vextractps	dword ptr [r11], xmm11, 0
00c79999      1  add	r11, rsi
00c7999c      2  vextractps	dword ptr [r11], xmm11, 1
00c799a2      1  add	r11, rsi
00c799a5      0  vextractps	dword ptr [r11], xmm11, 2
00c799ab      2  add	r11, rsi
00c799ae      0  vextractps	dword ptr [r11], xmm11, 3
00c799b4      1  add	r11, rsi
00c799b7      0  vperm2f128	ymm11, ymm11, ymm11, 1
00c799bd      3  vextractps	dword ptr [r11], xmm11, 0
00c799c3      4  add	r11, rsi
00c799c6      0  vextractps	dword ptr [r11], xmm11, 1
00c799cc      3  add	r11, rsi
00c799cf      1  vextractps	dword ptr [r11], xmm11, 2
00c799d5      1  add	r11, rsi
00c799d8      1  vextractps	dword ptr [r11], xmm11, 3
00c799de      1  add	r11, rsi
00c799e1      0  jmp	0xc78afa
00c799e6      0  ldmxcsr	dword ptr [rsp + 4]
00c799eb     10  add	rsp, 8
00c799ef      0  pop	r15
00c799f1      0  pop	r14
00c799f3      0  pop	r13
00c799f5      4  pop	r12
00c799f7      0  pop	rbx
00c799f8      0  pop	rsi
00c799f9      0  pop	rdi
00c799fa      7  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
00c79a03      0  vmovaps	xmm14, xmmword ptr [rsp + 0x80]
00c79a0c      0  vmovaps	xmm13, xmmword ptr [rsp + 0x70]
00c79a12      0  vmovaps	xmm12, xmmword ptr [rsp + 0x60]
00c79a18      6  vmovaps	xmm11, xmmword ptr [rsp + 0x50]
00c79a1e      0  vmovaps	xmm10, xmmword ptr [rsp + 0x40]
00c79a24      0  vmovaps	xmm9, xmmword ptr [rsp + 0x30]
00c79a2a      0  vmovaps	xmm8, xmmword ptr [rsp + 0x20]
00c79a30      1  vmovaps	xmm7, xmmword ptr [rsp + 0x10]
00c79a36      0  vmovaps	xmm6, xmmword ptr [rsp]
00c79a3b      0  mov	rsp, rbp
00c79a3e      0  pop	rbp
00c79a3f      5  ret
