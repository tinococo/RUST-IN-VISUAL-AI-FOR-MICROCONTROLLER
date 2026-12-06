00c77b50      1  push	rbp
00c77b51      1  mov	rbp, rsp
00c77b54      0  and	rsp, 0xfffffffffffffff0
00c77b58      0  lea	rsp, [rsp - 0xa0]
00c77b60      0  vmovaps	xmmword ptr [rsp], xmm6
00c77b65    432  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c77b6b      3  vmovaps	xmmword ptr [rsp + 0x20], xmm8
00c77b71      7  vmovaps	xmmword ptr [rsp + 0x30], xmm9
00c77b77      0  vmovaps	xmmword ptr [rsp + 0x40], xmm10
00c77b7d      0  vmovaps	xmmword ptr [rsp + 0x50], xmm11
00c77b83      1  vmovaps	xmmword ptr [rsp + 0x60], xmm12
00c77b89      0  vmovaps	xmmword ptr [rsp + 0x70], xmm13
00c77b8f      9  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c77b98      0  vmovaps	xmmword ptr [rsp + 0x90], xmm15
00c77ba1      1  push	rdi
00c77ba2      3  push	rsi
00c77ba3      0  mov	rdi, rcx
00c77ba6      0  push	rbx
00c77ba7      3  push	r12
00c77ba9      0  push	r13
00c77bab      5  push	r14
00c77bad      0  push	r15
00c77baf      0  sub	rsp, 8
00c77bb3      6  stmxcsr	dword ptr [rsp + 4]
00c77bb8      7  mov	rax, 0x1fc0
00c77bbf      0  mov	dword ptr [rsp], eax
00c77bc2      0  ldmxcsr	dword ptr [rsp]
00c77bc6     39  sub	rdi, 0x28
00c77bca     10  add	rdi, 0x28
00c77bce      1  mov	rax, qword ptr [rdi]
00c77bd1      2  mov	r8, 0x1d
00c77bd8     20  cmp	rax, 0
00c77bdc      1  cmovl	rax, r8
00c77be0      1  cmp	rax, 0x1d
00c77be4      3  cmovg	rax, r8
00c77be8      6  lea	r8, [rip + 0xb]
00c77bef      7  movsxd	r9, dword ptr [r8 + rax*4]
00c77bf3     62  lea	r8, [r8 + r9]
00c77bf7     10  jmp	r8
00c77c7e      2  mov	rax, 0
00c77c85      0  jmp	0xc78a1c
00c77c8a      3  vzeroall
00c77c8d     29  jmp	0xc77bca
00c77ca7    147  vbroadcastss	ymm14, dword ptr [rcx]
00c77cac    118  vmovaps	ymm12, ymmword ptr [rax]
00c77cb0    419  vmovaps	ymm13, ymmword ptr [rax + 0x20]
00c77cb5    596  vbroadcastss	ymm15, dword ptr [rcx + 4]
00c77cbb    181  vfmadd231ps	ymm0, ymm12, ymm14
00c77cc0    597  vfmadd231ps	ymm1, ymm13, ymm14
00c77cc5    364  vbroadcastss	ymm14, dword ptr [rcx + 8]
00c77ccb    126  vfmadd231ps	ymm2, ymm12, ymm15
00c77cd0    348  vfmadd231ps	ymm3, ymm13, ymm15
00c77cd5    470  vbroadcastss	ymm15, dword ptr [rcx + 0xc]
00c77cdb    134  vfmadd231ps	ymm4, ymm12, ymm14
00c77ce0    226  vfmadd231ps	ymm5, ymm13, ymm14
00c77ce5    489  vbroadcastss	ymm14, dword ptr [rcx + 0x10]
00c77ceb    297  vfmadd231ps	ymm6, ymm12, ymm15
00c77cf0    416  vfmadd231ps	ymm7, ymm13, ymm15
00c77cf5    320  vbroadcastss	ymm15, dword ptr [rcx + 0x14]
00c77cfb    183  vfmadd231ps	ymm8, ymm12, ymm14
00c77d00    344  vfmadd231ps	ymm9, ymm13, ymm14
00c77d05    199  vfmadd231ps	ymm10, ymm12, ymm15
00c77d0a    187  vfmadd231ps	ymm11, ymm13, ymm15
00c77d0f    226  add	rax, 0x40
00c77d13     87  add	rcx, 0x18
00c77d17    180  dec	rbx
00c77d1a      0  jne	0xc77ca7
00c77d1c      3  jmp	0xc77bca
00c7844a      1  mov	r10, qword ptr [rdi + 8]
00c7844e      0  mov	rsi, qword ptr [rdi + 0x10]
00c78452      0  mov	rbx, qword ptr [rdi + 0x18]
00c78456      0  mov	eax, 0
00c7845b      1  pinsrd	xmm14, eax, 0
00c78462    236  add	eax, esi
00c78464      0  pinsrd	xmm14, eax, 1
00c7846b     10  add	eax, esi
00c7846d      0  pinsrd	xmm14, eax, 2
00c78474      0  add	eax, esi
00c78476      0  pinsrd	xmm14, eax, 3
00c7847d      0  add	eax, esi
00c7847f      0  pinsrd	xmm15, eax, 0
00c78486      1  add	eax, esi
00c78488      0  pinsrd	xmm15, eax, 1
00c7848f      0  add	eax, esi
00c78491      0  pinsrd	xmm15, eax, 2
00c78498      0  add	eax, esi
00c7849a      4  pinsrd	xmm15, eax, 3
00c784a1      0  add	eax, esi
00c784a3      0  vperm2f128	ymm14, ymm14, ymm15, 0x20
00c784a9    165  lea	r8, [r10 + rsi*8]
00c784ad      0  vpcmpeqd	ymm15, ymm15, ymm15
00c784b2      2  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c784b8     24  vpcmpeqd	ymm15, ymm15, ymm15
00c784bd      0  vgatherdps	ymm13, ymmword ptr [r8 + ymm14], ymm15
00c784c3      4  add	r10, rbx
00c784c6      0  add	r8, rbx
00c784c9      0  vaddps	ymm0, ymm0, ymm12
00c784ce      0  vaddps	ymm1, ymm1, ymm13
00c784d3      1  vpcmpeqd	ymm15, ymm15, ymm15
00c784d8      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c784de      1  vpcmpeqd	ymm15, ymm15, ymm15
00c784e3      0  vgatherdps	ymm13, ymmword ptr [r8 + ymm14], ymm15
00c784e9      4  add	r10, rbx
00c784ec      0  add	r8, rbx
00c784ef      0  vaddps	ymm2, ymm2, ymm12
00c784f4      0  vaddps	ymm3, ymm3, ymm13
00c784f9      1  vpcmpeqd	ymm15, ymm15, ymm15
00c784fe      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c78504      7  vpcmpeqd	ymm15, ymm15, ymm15
00c78509      0  vgatherdps	ymm13, ymmword ptr [r8 + ymm14], ymm15
00c7850f      1  add	r10, rbx
00c78512      0  add	r8, rbx
00c78515      0  vaddps	ymm4, ymm4, ymm12
00c7851a      1  vaddps	ymm5, ymm5, ymm13
00c7851f      1  vpcmpeqd	ymm15, ymm15, ymm15
00c78524      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c7852a      0  vpcmpeqd	ymm15, ymm15, ymm15
00c7852f      0  vgatherdps	ymm13, ymmword ptr [r8 + ymm14], ymm15
00c78535      3  add	r10, rbx
00c78538      0  add	r8, rbx
00c7853b      0  vaddps	ymm6, ymm6, ymm12
00c78540      0  vaddps	ymm7, ymm7, ymm13
00c78545      0  vpcmpeqd	ymm15, ymm15, ymm15
00c7854a      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c78550      5  vpcmpeqd	ymm15, ymm15, ymm15
00c78555      0  vgatherdps	ymm13, ymmword ptr [r8 + ymm14], ymm15
00c7855b      7  add	r10, rbx
00c7855e      0  add	r8, rbx
00c78561      0  vaddps	ymm8, ymm8, ymm12
00c78566      0  vaddps	ymm9, ymm9, ymm13
00c7856b      0  vpcmpeqd	ymm15, ymm15, ymm15
00c78570      0  vgatherdps	ymm12, ymmword ptr [r10 + ymm14], ymm15
00c78576      2  vpcmpeqd	ymm15, ymm15, ymm15
00c7857b      0  vgatherdps	ymm13, ymmword ptr [r8 + ymm14], ymm15
00c78581      1  add	r10, rbx
00c78584      0  add	r8, rbx
00c78587      0  vaddps	ymm10, ymm10, ymm12
00c7858c      1  vaddps	ymm11, ymm11, ymm13
00c78591      0  jmp	0xc77bca
00c7860b      4  mov	r8, qword ptr [rdi + 8]
00c7860f      0  mov	rsi, qword ptr [rdi + 0x10]
00c78613      0  mov	rbx, qword ptr [rdi + 0x18]
00c78617      0  lea	r9, [r8 + rbx]
00c7861b      2  lea	r10, [r8 + rbx*2]
00c7861f      3  lea	r12, [r8 + rbx*4]
00c78623      0  lea	r11, [r10 + rbx]
00c78627      1  lea	r13, [r12 + rbx]
00c7862b      1  vextractps	dword ptr [r8], xmm0, 0
00c78631      0  add	r8, rsi
00c78634      0  vextractps	dword ptr [r9], xmm2, 0
00c7863a      2  add	r9, rsi
00c7863d      0  vextractps	dword ptr [r10], xmm4, 0
00c78643      6  add	r10, rsi
00c78646      0  vextractps	dword ptr [r11], xmm6, 0
00c7864c      1  add	r11, rsi
00c7864f      1  vextractps	dword ptr [r12], xmm8, 0
00c78656      4  add	r12, rsi
00c78659      1  vextractps	dword ptr [r13], xmm10, 0
00c78660      6  add	r13, rsi
00c78663      0  vextractps	dword ptr [r8], xmm0, 1
00c78669      0  add	r8, rsi
00c7866c      1  vextractps	dword ptr [r9], xmm2, 1
00c78672      0  add	r9, rsi
00c78675      3  vextractps	dword ptr [r10], xmm4, 1
00c7867b      1  add	r10, rsi
00c7867e      0  vextractps	dword ptr [r11], xmm6, 1
00c78684      0  add	r11, rsi
00c78687      0  vextractps	dword ptr [r12], xmm8, 1
00c7868e     10  add	r12, rsi
00c78691      0  vextractps	dword ptr [r13], xmm10, 1
00c78698      0  add	r13, rsi
00c7869b      0  vextractps	dword ptr [r8], xmm0, 2
00c786a1      3  add	r8, rsi
00c786a4      1  vextractps	dword ptr [r9], xmm2, 2
00c786aa      1  add	r9, rsi
00c786ad      0  vextractps	dword ptr [r10], xmm4, 2
00c786b3      2  add	r10, rsi
00c786b6      0  vextractps	dword ptr [r11], xmm6, 2
00c786bc      3  add	r11, rsi
00c786bf      6  vextractps	dword ptr [r12], xmm8, 2
00c786c6      1  add	r12, rsi
00c786c9      1  vextractps	dword ptr [r13], xmm10, 2
00c786d0      7  add	r13, rsi
00c786d3      0  vextractps	dword ptr [r8], xmm0, 3
00c786d9      9  add	r8, rsi
00c786dc      0  vextractps	dword ptr [r9], xmm2, 3
00c786e2      2  add	r9, rsi
00c786e5      0  vextractps	dword ptr [r10], xmm4, 3
00c786eb      5  add	r10, rsi
00c786ee      2  vextractps	dword ptr [r11], xmm6, 3
00c786f4      5  add	r11, rsi
00c786f7      0  vextractps	dword ptr [r12], xmm8, 3
00c786fe      5  add	r12, rsi
00c78701      0  vextractps	dword ptr [r13], xmm10, 3
00c78708      9  add	r13, rsi
00c7870b      3  vperm2f128	ymm0, ymm0, ymm1, 1
00c78711     16  vperm2f128	ymm2, ymm2, ymm3, 1
00c78717      2  vperm2f128	ymm4, ymm4, ymm5, 1
00c7871d      3  vperm2f128	ymm6, ymm6, ymm7, 1
00c78723      1  vperm2f128	ymm8, ymm8, ymm9, 1
00c78729      9  vperm2f128	ymm10, ymm10, ymm11, 1
00c7872f      1  vextractps	dword ptr [r8], xmm0, 0
00c78735      7  add	r8, rsi
00c78738      0  vextractps	dword ptr [r9], xmm2, 0
00c7873e      9  add	r9, rsi
00c78741      0  vextractps	dword ptr [r10], xmm4, 0
00c78747     10  add	r10, rsi
00c7874a      1  vextractps	dword ptr [r11], xmm6, 0
00c78750      6  add	r11, rsi
00c78753      1  vextractps	dword ptr [r12], xmm8, 0
00c7875a      8  add	r12, rsi
00c7875d      0  vextractps	dword ptr [r13], xmm10, 0
00c78764      3  add	r13, rsi
00c78767      1  vextractps	dword ptr [r8], xmm0, 1
00c7876d      7  add	r8, rsi
00c78770      0  vextractps	dword ptr [r9], xmm2, 1
00c78776     12  add	r9, rsi
00c78779      0  vextractps	dword ptr [r10], xmm4, 1
00c7877f     12  add	r10, rsi
00c78782      0  vextractps	dword ptr [r11], xmm6, 1
00c78788      4  add	r11, rsi
00c7878b      0  vextractps	dword ptr [r12], xmm8, 1
00c78792     11  add	r12, rsi
00c78795      1  vextractps	dword ptr [r13], xmm10, 1
00c7879c      3  add	r13, rsi
00c7879f      2  vextractps	dword ptr [r8], xmm0, 2
00c787a5      3  add	r8, rsi
00c787a8      0  vextractps	dword ptr [r9], xmm2, 2
00c787ae      6  add	r9, rsi
00c787b1      2  vextractps	dword ptr [r10], xmm4, 2
00c787b7      6  add	r10, rsi
00c787ba      0  vextractps	dword ptr [r11], xmm6, 2
00c787c0      3  add	r11, rsi
00c787c3      1  vextractps	dword ptr [r12], xmm8, 2
00c787ca      7  add	r12, rsi
00c787cd      0  vextractps	dword ptr [r13], xmm10, 2
00c787d4      4  add	r13, rsi
00c787d7      0  vextractps	dword ptr [r8], xmm0, 3
00c787dd      7  add	r8, rsi
00c787e0      2  vextractps	dword ptr [r9], xmm2, 3
00c787e6      6  add	r9, rsi
00c787e9      1  vextractps	dword ptr [r10], xmm4, 3
00c787ef      6  add	r10, rsi
00c787f2      0  vextractps	dword ptr [r11], xmm6, 3
00c787f8      5  add	r11, rsi
00c787fb      0  vextractps	dword ptr [r12], xmm8, 3
00c78802      8  add	r12, rsi
00c78805      1  vextractps	dword ptr [r13], xmm10, 3
00c7880c      6  add	r13, rsi
00c7880f      1  vperm2f128	ymm0, ymm0, ymm1, 2
00c78815     20  vperm2f128	ymm2, ymm2, ymm3, 2
00c7881b      7  vperm2f128	ymm4, ymm4, ymm5, 2
00c78821      3  vperm2f128	ymm6, ymm6, ymm7, 2
00c78827      3  vperm2f128	ymm8, ymm8, ymm9, 2
00c7882d      1  vperm2f128	ymm10, ymm10, ymm11, 2
00c78833      2  vextractps	dword ptr [r8], xmm0, 0
00c78839      6  add	r8, rsi
00c7883c      4  vextractps	dword ptr [r9], xmm2, 0
00c78842      6  add	r9, rsi
00c78845      0  vextractps	dword ptr [r10], xmm4, 0
00c7884b      1  add	r10, rsi
00c7884e      2  vextractps	dword ptr [r11], xmm6, 0
00c78854      1  add	r11, rsi
00c78857      4  vextractps	dword ptr [r12], xmm8, 0
00c7885e      5  add	r12, rsi
00c78861      0  vextractps	dword ptr [r13], xmm10, 0
00c78868      0  add	r13, rsi
00c7886b      0  vextractps	dword ptr [r8], xmm0, 1
00c78871      6  add	r8, rsi
00c78874      1  vextractps	dword ptr [r9], xmm2, 1
00c7887a      6  add	r9, rsi
00c7887d      0  vextractps	dword ptr [r10], xmm4, 1
00c78883      5  add	r10, rsi
00c78886      1  vextractps	dword ptr [r11], xmm6, 1
00c7888c      4  add	r11, rsi
00c7888f      0  vextractps	dword ptr [r12], xmm8, 1
00c78896      8  add	r12, rsi
00c78899      0  vextractps	dword ptr [r13], xmm10, 1
00c788a0      3  add	r13, rsi
00c788a3      2  vextractps	dword ptr [r8], xmm0, 2
00c788a9     10  add	r8, rsi
00c788ac      0  vextractps	dword ptr [r9], xmm2, 2
00c788b2      6  add	r9, rsi
00c788b5      0  vextractps	dword ptr [r10], xmm4, 2
00c788bb      7  add	r10, rsi
00c788be      0  vextractps	dword ptr [r11], xmm6, 2
00c788c4      3  add	r11, rsi
00c788c7      0  vextractps	dword ptr [r12], xmm8, 2
00c788ce     10  add	r12, rsi
00c788d1      0  vextractps	dword ptr [r13], xmm10, 2
00c788d8      8  add	r13, rsi
00c788db      0  vextractps	dword ptr [r8], xmm0, 3
00c788e1      5  add	r8, rsi
00c788e4      0  vextractps	dword ptr [r9], xmm2, 3
00c788ea      3  add	r9, rsi
00c788ed      0  vextractps	dword ptr [r10], xmm4, 3
00c788f3      6  add	r10, rsi
00c788f6      0  vextractps	dword ptr [r11], xmm6, 3
00c788fc      6  add	r11, rsi
00c788ff      0  vextractps	dword ptr [r12], xmm8, 3
00c78906      7  add	r12, rsi
00c78909      0  vextractps	dword ptr [r13], xmm10, 3
00c78910      7  add	r13, rsi
00c78913      0  vperm2f128	ymm0, ymm0, ymm1, 3
00c78919     11  vperm2f128	ymm2, ymm2, ymm3, 3
00c7891f      5  vperm2f128	ymm4, ymm4, ymm5, 3
00c78925      2  vperm2f128	ymm6, ymm6, ymm7, 3
00c7892b      4  vperm2f128	ymm8, ymm8, ymm9, 3
00c78931      4  vperm2f128	ymm10, ymm10, ymm11, 3
00c78937      3  vextractps	dword ptr [r8], xmm0, 0
00c7893d      8  add	r8, rsi
00c78940      1  vextractps	dword ptr [r9], xmm2, 0
00c78946      2  add	r9, rsi
00c78949      0  vextractps	dword ptr [r10], xmm4, 0
00c7894f     11  add	r10, rsi
00c78952      0  vextractps	dword ptr [r11], xmm6, 0
00c78958      4  add	r11, rsi
00c7895b      0  vextractps	dword ptr [r12], xmm8, 0
00c78962      1  add	r12, rsi
00c78965      4  vextractps	dword ptr [r13], xmm10, 0
00c7896c      4  add	r13, rsi
00c7896f      1  vextractps	dword ptr [r8], xmm0, 1
00c78975      8  add	r8, rsi
00c78978      0  vextractps	dword ptr [r9], xmm2, 1
00c7897e      5  add	r9, rsi
00c78981      4  vextractps	dword ptr [r10], xmm4, 1
00c78987      0  add	r10, rsi
00c7898a      2  vextractps	dword ptr [r11], xmm6, 1
00c78990      1  add	r11, rsi
00c78993      1  vextractps	dword ptr [r12], xmm8, 1
00c7899a     10  add	r12, rsi
00c7899d      1  vextractps	dword ptr [r13], xmm10, 1
00c789a4      4  add	r13, rsi
00c789a7      2  vextractps	dword ptr [r8], xmm0, 2
00c789ad      3  add	r8, rsi
00c789b0      4  vextractps	dword ptr [r9], xmm2, 2
00c789b6      2  add	r9, rsi
00c789b9      1  vextractps	dword ptr [r10], xmm4, 2
00c789bf      5  add	r10, rsi
00c789c2      0  vextractps	dword ptr [r11], xmm6, 2
00c789c8      8  add	r11, rsi
00c789cb      3  vextractps	dword ptr [r12], xmm8, 2
00c789d2      2  add	r12, rsi
00c789d5      0  vextractps	dword ptr [r13], xmm10, 2
00c789dc      3  add	r13, rsi
00c789df      1  vextractps	dword ptr [r8], xmm0, 3
00c789e5     10  add	r8, rsi
00c789e8      2  vextractps	dword ptr [r9], xmm2, 3
00c789ee      5  add	r9, rsi
00c789f1      0  vextractps	dword ptr [r10], xmm4, 3
00c789f7      5  add	r10, rsi
00c789fa      0  vextractps	dword ptr [r11], xmm6, 3
00c78a00      9  add	r11, rsi
00c78a03      0  vextractps	dword ptr [r12], xmm8, 3
00c78a0a      4  add	r12, rsi
00c78a0d      0  vextractps	dword ptr [r13], xmm10, 3
00c78a14      3  add	r13, rsi
00c78a17      2  jmp	0xc77bca
00c78a1c      0  ldmxcsr	dword ptr [rsp + 4]
00c78a21     23  add	rsp, 8
00c78a25      0  pop	r15
00c78a27      0  pop	r14
00c78a29      0  pop	r13
00c78a2b      8  pop	r12
00c78a2d      0  pop	rbx
00c78a2e      0  pop	rsi
00c78a2f      0  pop	rdi
00c78a30      7  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
00c78a39      0  vmovaps	xmm14, xmmword ptr [rsp + 0x80]
00c78a42      0  vmovaps	xmm13, xmmword ptr [rsp + 0x70]
00c78a48      0  vmovaps	xmm12, xmmword ptr [rsp + 0x60]
00c78a4e      3  vmovaps	xmm11, xmmword ptr [rsp + 0x50]
00c78a54      0  vmovaps	xmm10, xmmword ptr [rsp + 0x40]
00c78a5a      0  vmovaps	xmm9, xmmword ptr [rsp + 0x30]
00c78a60      0  vmovaps	xmm8, xmmword ptr [rsp + 0x20]
00c78a66      7  vmovaps	xmm7, xmmword ptr [rsp + 0x10]
00c78a6c      0  vmovaps	xmm6, xmmword ptr [rsp]
00c78a71      0  mov	rsp, rbp
00c78a74      0  pop	rbp
00c78a75      3  ret
