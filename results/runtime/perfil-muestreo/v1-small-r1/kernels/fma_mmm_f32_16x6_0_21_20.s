00c77b50      0  push	rbp
00c77b51      0  mov	rbp, rsp
00c77b54      0  and	rsp, 0xfffffffffffffff0
00c77b58      0  lea	rsp, [rsp - 0xa0]
00c77b60      0  vmovaps	xmmword ptr [rsp], xmm6
00c77b65     70  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c77b6b      0  vmovaps	xmmword ptr [rsp + 0x20], xmm8
00c77b71      1  vmovaps	xmmword ptr [rsp + 0x30], xmm9
00c77b77      1  vmovaps	xmmword ptr [rsp + 0x40], xmm10
00c77b7d      0  vmovaps	xmmword ptr [rsp + 0x50], xmm11
00c77b83      0  vmovaps	xmmword ptr [rsp + 0x60], xmm12
00c77b89      0  vmovaps	xmmword ptr [rsp + 0x70], xmm13
00c77b8f      2  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c77b98      0  vmovaps	xmmword ptr [rsp + 0x90], xmm15
00c77ba1      0  push	rdi
00c77ba2      1  push	rsi
00c77ba3      0  mov	rdi, rcx
00c77ba6      0  push	rbx
00c77ba7      0  push	r12
00c77ba9      0  push	r13
00c77bab      4  push	r14
00c77bad      0  push	r15
00c77baf      0  sub	rsp, 8
00c77bb3      2  stmxcsr	dword ptr [rsp + 4]
00c77bb8      2  mov	rax, 0x1fc0
00c77bbf      0  mov	dword ptr [rsp], eax
00c77bc2      0  ldmxcsr	dword ptr [rsp]
00c77bc6      6  sub	rdi, 0x28
00c77bca      4  add	rdi, 0x28
00c77bce      0  mov	rax, qword ptr [rdi]
00c77bd1      1  mov	r8, 0x1d
00c77bd8      3  cmp	rax, 0
00c77bdc      0  cmovl	rax, r8
00c77be0      0  cmp	rax, 0x1d
00c77be4      0  cmovg	rax, r8
00c77be8      4  lea	r8, [rip + 0xb]
00c77bef      3  movsxd	r9, dword ptr [r8 + rax*4]
00c77bf3     20  lea	r8, [r8 + r9]
00c77bf7      3  jmp	r8
00c77c7e      1  mov	rax, 0
00c77c85      0  jmp	0xc78a1c
00c77c8a      1  vzeroall
00c77c8d     11  jmp	0xc77bca
00c77c96      2  mov	rax, qword ptr [rdi + 0x10]
00c77c9a      0  mov	rbx, qword ptr [rdi + 8]
00c77c9e      0  test	rbx, rbx
00c77ca1      0  je	0xc77bca
00c77ca7     86  vbroadcastss	ymm14, dword ptr [rcx]
00c77cac     76  vmovaps	ymm12, ymmword ptr [rax]
00c77cb0    423  vmovaps	ymm13, ymmword ptr [rax + 0x20]
00c77cb5    215  vbroadcastss	ymm15, dword ptr [rcx + 4]
00c77cbb     94  vfmadd231ps	ymm0, ymm12, ymm14
00c77cc0    419  vfmadd231ps	ymm1, ymm13, ymm14
00c77cc5    246  vbroadcastss	ymm14, dword ptr [rcx + 8]
00c77ccb     89  vfmadd231ps	ymm2, ymm12, ymm15
00c77cd0    221  vfmadd231ps	ymm3, ymm13, ymm15
00c77cd5    316  vbroadcastss	ymm15, dword ptr [rcx + 0xc]
00c77cdb     93  vfmadd231ps	ymm4, ymm12, ymm14
00c77ce0    144  vfmadd231ps	ymm5, ymm13, ymm14
00c77ce5    307  vbroadcastss	ymm14, dword ptr [rcx + 0x10]
00c77ceb    229  vfmadd231ps	ymm6, ymm12, ymm15
00c77cf0    256  vfmadd231ps	ymm7, ymm13, ymm15
00c77cf5    219  vbroadcastss	ymm15, dword ptr [rcx + 0x14]
00c77cfb    136  vfmadd231ps	ymm8, ymm12, ymm14
00c77d00    220  vfmadd231ps	ymm9, ymm13, ymm14
00c77d05    140  vfmadd231ps	ymm10, ymm12, ymm15
00c77d0a    113  vfmadd231ps	ymm11, ymm13, ymm15
00c77d0f    150  add	rax, 0x40
00c77d13     56  add	rcx, 0x18
00c77d17    100  dec	rbx
00c77d1a      0  jne	0xc77ca7
00c77d1c      0  jmp	0xc77bca
00c7860b      2  mov	r8, qword ptr [rdi + 8]
00c7860f      0  mov	rsi, qword ptr [rdi + 0x10]
00c78613      0  mov	rbx, qword ptr [rdi + 0x18]
00c78617      0  lea	r9, [r8 + rbx]
00c7861b      0  lea	r10, [r8 + rbx*2]
00c7861f      0  lea	r12, [r8 + rbx*4]
00c78623      0  lea	r11, [r10 + rbx]
00c78627      1  lea	r13, [r12 + rbx]
00c7862b      1  vextractps	dword ptr [r8], xmm0, 0
00c78631      0  add	r8, rsi
00c78634      0  vextractps	dword ptr [r9], xmm2, 0
00c7863a      0  add	r9, rsi
00c7863d      0  vextractps	dword ptr [r10], xmm4, 0
00c78643      1  add	r10, rsi
00c78646      0  vextractps	dword ptr [r11], xmm6, 0
00c7864c      0  add	r11, rsi
00c7864f      0  vextractps	dword ptr [r12], xmm8, 0
00c78656      1  add	r12, rsi
00c78659      0  vextractps	dword ptr [r13], xmm10, 0
00c78660      1  add	r13, rsi
00c78663      0  vextractps	dword ptr [r8], xmm0, 1
00c78669      1  add	r8, rsi
00c7866c      0  vextractps	dword ptr [r9], xmm2, 1
00c78672      1  add	r9, rsi
00c78675      0  vextractps	dword ptr [r10], xmm4, 1
00c7867b      0  add	r10, rsi
00c7867e      0  vextractps	dword ptr [r11], xmm6, 1
00c78684      0  add	r11, rsi
00c78687      0  vextractps	dword ptr [r12], xmm8, 1
00c7868e      0  add	r12, rsi
00c78691      0  vextractps	dword ptr [r13], xmm10, 1
00c78698      0  add	r13, rsi
00c7869b      0  vextractps	dword ptr [r8], xmm0, 2
00c786a1      0  add	r8, rsi
00c786a4      0  vextractps	dword ptr [r9], xmm2, 2
00c786aa      1  add	r9, rsi
00c786ad      0  vextractps	dword ptr [r10], xmm4, 2
00c786b3      0  add	r10, rsi
00c786b6      0  vextractps	dword ptr [r11], xmm6, 2
00c786bc      0  add	r11, rsi
00c786bf      0  vextractps	dword ptr [r12], xmm8, 2
00c786c6      0  add	r12, rsi
00c786c9      0  vextractps	dword ptr [r13], xmm10, 2
00c786d0      1  add	r13, rsi
00c786d3      1  vextractps	dword ptr [r8], xmm0, 3
00c786d9      0  add	r8, rsi
00c786dc      0  vextractps	dword ptr [r9], xmm2, 3
00c786e2      0  add	r9, rsi
00c786e5      0  vextractps	dword ptr [r10], xmm4, 3
00c786eb      1  add	r10, rsi
00c786ee      1  vextractps	dword ptr [r11], xmm6, 3
00c786f4      0  add	r11, rsi
00c786f7      0  vextractps	dword ptr [r12], xmm8, 3
00c786fe      0  add	r12, rsi
00c78701      0  vextractps	dword ptr [r13], xmm10, 3
00c78708      2  add	r13, rsi
00c7870b      1  vperm2f128	ymm0, ymm0, ymm1, 1
00c78711      0  vperm2f128	ymm2, ymm2, ymm3, 1
00c78717      0  vperm2f128	ymm4, ymm4, ymm5, 1
00c7871d      1  vperm2f128	ymm6, ymm6, ymm7, 1
00c78723      0  vperm2f128	ymm8, ymm8, ymm9, 1
00c78729      0  vperm2f128	ymm10, ymm10, ymm11, 1
00c7872f      0  vextractps	dword ptr [r8], xmm0, 0
00c78735      1  add	r8, rsi
00c78738      0  vextractps	dword ptr [r9], xmm2, 0
00c7873e      0  add	r9, rsi
00c78741      0  vextractps	dword ptr [r10], xmm4, 0
00c78747      0  add	r10, rsi
00c7874a      0  vextractps	dword ptr [r11], xmm6, 0
00c78750      0  add	r11, rsi
00c78753      0  vextractps	dword ptr [r12], xmm8, 0
00c7875a      4  add	r12, rsi
00c7875d      0  vextractps	dword ptr [r13], xmm10, 0
00c78764      0  add	r13, rsi
00c78767      0  vextractps	dword ptr [r8], xmm0, 1
00c7876d      1  add	r8, rsi
00c78770      0  vextractps	dword ptr [r9], xmm2, 1
00c78776      1  add	r9, rsi
00c78779      0  vextractps	dword ptr [r10], xmm4, 1
00c7877f      2  add	r10, rsi
00c78782      0  vextractps	dword ptr [r11], xmm6, 1
00c78788      0  add	r11, rsi
00c7878b      0  vextractps	dword ptr [r12], xmm8, 1
00c78792      0  add	r12, rsi
00c78795      0  vextractps	dword ptr [r13], xmm10, 1
00c7879c      0  add	r13, rsi
00c7879f      0  vextractps	dword ptr [r8], xmm0, 2
00c787a5      1  add	r8, rsi
00c787a8      0  vextractps	dword ptr [r9], xmm2, 2
00c787ae      0  add	r9, rsi
00c787b1      0  vextractps	dword ptr [r10], xmm4, 2
00c787b7      2  add	r10, rsi
00c787ba      0  vextractps	dword ptr [r11], xmm6, 2
00c787c0      0  add	r11, rsi
00c787c3      0  vextractps	dword ptr [r12], xmm8, 2
00c787ca      5  add	r12, rsi
00c787cd      1  vextractps	dword ptr [r13], xmm10, 2
00c787d4      3  add	r13, rsi
00c787d7      0  vextractps	dword ptr [r8], xmm0, 3
00c787dd      0  add	r8, rsi
00c787e0      0  vextractps	dword ptr [r9], xmm2, 3
00c787e6      2  add	r9, rsi
00c787e9      0  vextractps	dword ptr [r10], xmm4, 3
00c787ef      1  add	r10, rsi
00c787f2      0  vextractps	dword ptr [r11], xmm6, 3
00c787f8      3  add	r11, rsi
00c787fb      0  vextractps	dword ptr [r12], xmm8, 3
00c78802      0  add	r12, rsi
00c78805      0  vextractps	dword ptr [r13], xmm10, 3
00c7880c      2  add	r13, rsi
00c7880f      1  vperm2f128	ymm0, ymm0, ymm1, 2
00c78815      1  vperm2f128	ymm2, ymm2, ymm3, 2
00c7881b      0  vperm2f128	ymm4, ymm4, ymm5, 2
00c78821      0  vperm2f128	ymm6, ymm6, ymm7, 2
00c78827      2  vperm2f128	ymm8, ymm8, ymm9, 2
00c7882d      0  vperm2f128	ymm10, ymm10, ymm11, 2
00c78833      3  vextractps	dword ptr [r8], xmm0, 0
00c78839      0  add	r8, rsi
00c7883c      0  vextractps	dword ptr [r9], xmm2, 0
00c78842      2  add	r9, rsi
00c78845      0  vextractps	dword ptr [r10], xmm4, 0
00c7884b      1  add	r10, rsi
00c7884e      0  vextractps	dword ptr [r11], xmm6, 0
00c78854      1  add	r11, rsi
00c78857      0  vextractps	dword ptr [r12], xmm8, 0
00c7885e      3  add	r12, rsi
00c78861      1  vextractps	dword ptr [r13], xmm10, 0
00c78868      1  add	r13, rsi
00c7886b      0  vextractps	dword ptr [r8], xmm0, 1
00c78871      1  add	r8, rsi
00c78874      1  vextractps	dword ptr [r9], xmm2, 1
00c7887a      0  add	r9, rsi
00c7887d      0  vextractps	dword ptr [r10], xmm4, 1
00c78883      0  add	r10, rsi
00c78886      0  vextractps	dword ptr [r11], xmm6, 1
00c7888c      0  add	r11, rsi
00c7888f      0  vextractps	dword ptr [r12], xmm8, 1
00c78896      0  add	r12, rsi
00c78899      0  vextractps	dword ptr [r13], xmm10, 1
00c788a0      1  add	r13, rsi
00c788a3      0  vextractps	dword ptr [r8], xmm0, 2
00c788a9      3  add	r8, rsi
00c788ac      0  vextractps	dword ptr [r9], xmm2, 2
00c788b2      1  add	r9, rsi
00c788b5      0  vextractps	dword ptr [r10], xmm4, 2
00c788bb      5  add	r10, rsi
00c788be      0  vextractps	dword ptr [r11], xmm6, 2
00c788c4      0  add	r11, rsi
00c788c7      0  vextractps	dword ptr [r12], xmm8, 2
00c788ce      1  add	r12, rsi
00c788d1      0  vextractps	dword ptr [r13], xmm10, 2
00c788d8      1  add	r13, rsi
00c788db      0  vextractps	dword ptr [r8], xmm0, 3
00c788e1      1  add	r8, rsi
00c788e4      0  vextractps	dword ptr [r9], xmm2, 3
00c788ea      0  add	r9, rsi
00c788ed      0  vextractps	dword ptr [r10], xmm4, 3
00c788f3      2  add	r10, rsi
00c788f6      0  vextractps	dword ptr [r11], xmm6, 3
00c788fc      0  add	r11, rsi
00c788ff      0  vextractps	dword ptr [r12], xmm8, 3
00c78906      4  add	r12, rsi
00c78909      0  vextractps	dword ptr [r13], xmm10, 3
00c78910      1  add	r13, rsi
00c78913      0  vperm2f128	ymm0, ymm0, ymm1, 3
00c78919      0  vperm2f128	ymm2, ymm2, ymm3, 3
00c7891f      2  vperm2f128	ymm4, ymm4, ymm5, 3
00c78925      1  vperm2f128	ymm6, ymm6, ymm7, 3
00c7892b      0  vperm2f128	ymm8, ymm8, ymm9, 3
00c78931      4  vperm2f128	ymm10, ymm10, ymm11, 3
00c78937      3  vextractps	dword ptr [r8], xmm0, 0
00c7893d      0  add	r8, rsi
00c78940      0  vextractps	dword ptr [r9], xmm2, 0
00c78946      0  add	r9, rsi
00c78949      0  vextractps	dword ptr [r10], xmm4, 0
00c7894f      3  add	r10, rsi
00c78952      0  vextractps	dword ptr [r11], xmm6, 0
00c78958      2  add	r11, rsi
00c7895b      0  vextractps	dword ptr [r12], xmm8, 0
00c78962      0  add	r12, rsi
00c78965      0  vextractps	dword ptr [r13], xmm10, 0
00c7896c      0  add	r13, rsi
00c7896f      0  vextractps	dword ptr [r8], xmm0, 1
00c78975      1  add	r8, rsi
00c78978      0  vextractps	dword ptr [r9], xmm2, 1
00c7897e      2  add	r9, rsi
00c78981      1  vextractps	dword ptr [r10], xmm4, 1
00c78987      0  add	r10, rsi
00c7898a      0  vextractps	dword ptr [r11], xmm6, 1
00c78990      0  add	r11, rsi
00c78993      0  vextractps	dword ptr [r12], xmm8, 1
00c7899a      3  add	r12, rsi
00c7899d      0  vextractps	dword ptr [r13], xmm10, 1
00c789a4      2  add	r13, rsi
00c789a7      0  vextractps	dword ptr [r8], xmm0, 2
00c789ad      3  add	r8, rsi
00c789b0      2  vextractps	dword ptr [r9], xmm2, 2
00c789b6      0  add	r9, rsi
00c789b9      0  vextractps	dword ptr [r10], xmm4, 2
00c789bf      2  add	r10, rsi
00c789c2      0  vextractps	dword ptr [r11], xmm6, 2
00c789c8      3  add	r11, rsi
00c789cb      1  vextractps	dword ptr [r12], xmm8, 2
00c789d2      0  add	r12, rsi
00c789d5      1  vextractps	dword ptr [r13], xmm10, 2
00c789dc      0  add	r13, rsi
00c789df      0  vextractps	dword ptr [r8], xmm0, 3
00c789e5      1  add	r8, rsi
00c789e8      0  vextractps	dword ptr [r9], xmm2, 3
00c789ee      1  add	r9, rsi
00c789f1      0  vextractps	dword ptr [r10], xmm4, 3
00c789f7      1  add	r10, rsi
00c789fa      1  vextractps	dword ptr [r11], xmm6, 3
00c78a00      0  add	r11, rsi
00c78a03      0  vextractps	dword ptr [r12], xmm8, 3
00c78a0a      0  add	r12, rsi
00c78a0d      0  vextractps	dword ptr [r13], xmm10, 3
00c78a14      2  add	r13, rsi
00c78a17      0  jmp	0xc77bca
00c78a1c      0  ldmxcsr	dword ptr [rsp + 4]
00c78a21      8  add	rsp, 8
00c78a25      0  pop	r15
00c78a27      0  pop	r14
00c78a29      0  pop	r13
00c78a2b      1  pop	r12
00c78a2d      0  pop	rbx
00c78a2e      0  pop	rsi
00c78a2f      0  pop	rdi
00c78a30      3  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
00c78a39      0  vmovaps	xmm14, xmmword ptr [rsp + 0x80]
00c78a42      0  vmovaps	xmm13, xmmword ptr [rsp + 0x70]
00c78a48      0  vmovaps	xmm12, xmmword ptr [rsp + 0x60]
00c78a4e      4  vmovaps	xmm11, xmmword ptr [rsp + 0x50]
00c78a54      0  vmovaps	xmm10, xmmword ptr [rsp + 0x40]
00c78a5a      0  vmovaps	xmm9, xmmword ptr [rsp + 0x30]
00c78a60      0  vmovaps	xmm8, xmmword ptr [rsp + 0x20]
00c78a66      0  vmovaps	xmm7, xmmword ptr [rsp + 0x10]
00c78a6c      0  vmovaps	xmm6, xmmword ptr [rsp]
00c78a71      0  mov	rsp, rbp
00c78a74      0  pop	rbp
00c78a75      2  ret
