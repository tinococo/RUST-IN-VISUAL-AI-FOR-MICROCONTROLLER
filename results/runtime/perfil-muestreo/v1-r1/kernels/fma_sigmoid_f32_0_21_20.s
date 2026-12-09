00c73080      2  push	rbp
00c73081      0  mov	rbp, rsp
00c73084      0  and	rsp, 0xfffffffffffffff0
00c73088      0  lea	rsp, [rsp - 0xa0]
00c73090      0  vmovaps	xmmword ptr [rsp], xmm6
00c73095      0  vmovaps	xmmword ptr [rsp + 0x10], xmm7
00c7309b      0  vmovaps	xmmword ptr [rsp + 0x20], xmm8
00c730a1      0  vmovaps	xmmword ptr [rsp + 0x30], xmm9
00c730a7      0  vmovaps	xmmword ptr [rsp + 0x40], xmm10
00c730ad      0  vmovaps	xmmword ptr [rsp + 0x50], xmm11
00c730b3      0  vmovaps	xmmword ptr [rsp + 0x60], xmm12
00c730b9      0  vmovaps	xmmword ptr [rsp + 0x70], xmm13
00c730bf      0  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c730c8      1  vmovaps	xmmword ptr [rsp + 0x90], xmm15
00c730d1      0  push	rdi
00c730d2      0  push	rsi
00c730d3      0  mov	rdi, rcx
00c730d6      0  mov	rsi, rdx
00c730d9      0  push	rbx
00c730da      0  push	r12
00c730dc      0  push	r13
00c730de      0  push	r14
00c730e0      0  push	r15
00c730e2      0  sub	rsp, 8
00c730e6      0  stmxcsr	dword ptr [rsp + 4]
00c730eb      0  mov	rax, 0x1fc0
00c730f2      0  mov	dword ptr [rsp], eax
00c730f5      0  ldmxcsr	dword ptr [rsp]
00c730f9      1  cmp	rsi, 0
00c730fd      1  je	0xc733ef
00c73103      0  cmp	rsi, 0x20
00c73107      0  jl	0xc7330c
00c7310d     16  vmovaps	ymm4, ymmword ptr [rdi]
00c73111      9  vmovaps	ymm5, ymmword ptr [rdi + 0x20]
00c73116    501  vmovaps	ymm6, ymmword ptr [rdi + 0x40]
00c7311b     24  vmovaps	ymm7, ymmword ptr [rdi + 0x60]
00c73120    142  vbroadcastss	ymm0, dword ptr [rip + 0x320]
00c73129     34  vbroadcastss	ymm1, dword ptr [rip + 0x31b]
00c73132      3  vbroadcastss	ymm2, dword ptr [rip + 0x316]
00c7313b     16  vbroadcastss	ymm3, dword ptr [rip + 0x311]
00c73144      8  vmaxps	ymm4, ymm4, ymm0
00c73148     11  vmaxps	ymm5, ymm5, ymm0
00c7314c      9  vmaxps	ymm6, ymm6, ymm0
00c73150     20  vmaxps	ymm7, ymm7, ymm0
00c73154     34  vbroadcastss	ymm0, dword ptr [rip + 0x2fc]
00c7315d     18  vminps	ymm4, ymm4, ymm1
00c73161      9  vminps	ymm5, ymm5, ymm1
00c73165      7  vminps	ymm6, ymm6, ymm1
00c73169     15  vminps	ymm7, ymm7, ymm1
00c7316d     15  vbroadcastss	ymm1, dword ptr [rip + 0x2e7]
00c73176      6  vmulps	ymm8, ymm4, ymm4
00c7317a      9  vmulps	ymm9, ymm5, ymm5
00c7317e     13  vmulps	ymm10, ymm6, ymm6
00c73182     28  vmulps	ymm11, ymm7, ymm7
00c73186     10  vmovaps	ymm12, ymm2
00c7318a      6  vmovaps	ymm13, ymm2
00c7318e     11  vmovaps	ymm14, ymm2
00c73192     17  vmovaps	ymm15, ymm2
00c73196      5  vbroadcastss	ymm2, dword ptr [rip + 0x2c2]
00c7319f     14  vfmadd132ps	ymm12, ymm3, ymm8
00c731a4     10  vfmadd132ps	ymm13, ymm3, ymm9
00c731a9     17  vfmadd132ps	ymm14, ymm3, ymm10
00c731ae     16  vfmadd132ps	ymm15, ymm3, ymm11
00c731b3     14  vbroadcastss	ymm3, dword ptr [rip + 0x2a9]
00c731bc     11  vfmadd132ps	ymm12, ymm0, ymm8
00c731c1     14  vfmadd132ps	ymm13, ymm0, ymm9
00c731c6      8  vfmadd132ps	ymm14, ymm0, ymm10
00c731cb     18  vfmadd132ps	ymm15, ymm0, ymm11
00c731d0     18  vbroadcastss	ymm0, dword ptr [rip + 0x290]
00c731d9     23  vfmadd132ps	ymm12, ymm1, ymm8
00c731de      5  vfmadd132ps	ymm13, ymm1, ymm9
00c731e3      5  vfmadd132ps	ymm14, ymm1, ymm10
00c731e8     16  vfmadd132ps	ymm15, ymm1, ymm11
00c731ed     20  vbroadcastss	ymm1, dword ptr [rip + 0x277]
00c731f6      5  vfmadd132ps	ymm12, ymm2, ymm8
00c731fb     10  vfmadd132ps	ymm13, ymm2, ymm9
00c73200     12  vfmadd132ps	ymm14, ymm2, ymm10
00c73205     37  vfmadd132ps	ymm15, ymm2, ymm11
00c7320a     18  vbroadcastss	ymm2, dword ptr [rip + 0x25e]
00c73213      7  vfmadd132ps	ymm12, ymm3, ymm8
00c73218     10  vfmadd132ps	ymm13, ymm3, ymm9
00c7321d     23  vfmadd132ps	ymm14, ymm3, ymm10
00c73222      9  vfmadd132ps	ymm15, ymm3, ymm11
00c73227     41  vbroadcastss	ymm3, dword ptr [rip + 0x245]
00c73230     26  vfmadd132ps	ymm12, ymm0, ymm8
00c73235     49  vfmadd132ps	ymm13, ymm0, ymm9
00c7323a     21  vfmadd132ps	ymm14, ymm0, ymm10
00c7323f     33  vfmadd132ps	ymm15, ymm0, ymm11
00c73244     27  vbroadcastss	ymm0, dword ptr [rip + 0x22c]
00c7324d     12  vmulps	ymm4, ymm4, ymm12
00c73252     23  vmulps	ymm5, ymm5, ymm13
00c73257     27  vmulps	ymm6, ymm6, ymm14
00c7325c     35  vmulps	ymm7, ymm7, ymm15
00c73261     36  vmovaps	ymm12, ymm1
00c73265      5  vmovaps	ymm13, ymm1
00c73269      9  vmovaps	ymm14, ymm1
00c7326d      6  vmovaps	ymm15, ymm1
00c73271     12  vbroadcastss	ymm1, dword ptr [rip + 0x203]
00c7327a      9  vfmadd132ps	ymm12, ymm2, ymm8
00c7327f     15  vfmadd132ps	ymm13, ymm2, ymm9
00c73284     22  vfmadd132ps	ymm14, ymm2, ymm10
00c73289     29  vfmadd132ps	ymm15, ymm2, ymm11
00c7328e      2  vfmadd132ps	ymm12, ymm3, ymm8
00c73293      5  vfmadd132ps	ymm13, ymm3, ymm9
00c73298      6  vfmadd132ps	ymm14, ymm3, ymm10
00c7329d     12  vfmadd132ps	ymm15, ymm3, ymm11
00c732a2     19  vfmadd132ps	ymm12, ymm0, ymm8
00c732a7     23  vfmadd132ps	ymm13, ymm0, ymm9
00c732ac     31  vfmadd132ps	ymm14, ymm0, ymm10
00c732b1     54  vfmadd132ps	ymm15, ymm0, ymm11
00c732b6      5  vdivps	ymm4, ymm4, ymm12
00c732bb    578  vdivps	ymm5, ymm5, ymm13
00c732c0    466  vdivps	ymm6, ymm6, ymm14
00c732c5    230  vdivps	ymm7, ymm7, ymm15
00c732ca    193  vaddps	ymm4, ymm4, ymm1
00c732ce     34  vaddps	ymm5, ymm5, ymm1
00c732d2     52  vaddps	ymm6, ymm6, ymm1
00c732d6     74  vaddps	ymm7, ymm7, ymm1
00c732da     90  vmovaps	ymmword ptr [rdi], ymm4
00c732de      5  vmovaps	ymmword ptr [rdi + 0x20], ymm5
00c732e3      9  vmovaps	ymmword ptr [rdi + 0x40], ymm6
00c732e8     16  vmovaps	ymmword ptr [rdi + 0x60], ymm7
00c732ed     24  add	rdi, 0x80
00c732f4      8  sub	rsi, 0x20
00c732f8      6  cmp	rsi, 0x20
00c732fc      0  jg	0xc7310d
00c73302      0  cmp	rsi, 0
00c73306      0  je	0xc733ef
00c7330c      1  vmovaps	ymm4, ymmword ptr [rdi]
00c73310      0  vbroadcastss	ymm0, dword ptr [rip + 0x130]
00c73319      0  vbroadcastss	ymm1, dword ptr [rip + 0x12b]
00c73322      0  vbroadcastss	ymm2, dword ptr [rip + 0x126]
00c7332b      0  vbroadcastss	ymm3, dword ptr [rip + 0x121]
00c73334      0  vmaxps	ymm4, ymm4, ymm0
00c73338      1  vbroadcastss	ymm0, dword ptr [rip + 0x118]
00c73341      1  vminps	ymm4, ymm4, ymm1
00c73345      0  vbroadcastss	ymm1, dword ptr [rip + 0x10f]
00c7334e      0  vmulps	ymm8, ymm4, ymm4
00c73352      0  vmovaps	ymm12, ymm2
00c73356      0  vbroadcastss	ymm2, dword ptr [rip + 0x102]
00c7335f      0  vfmadd132ps	ymm12, ymm3, ymm8
00c73364      1  vbroadcastss	ymm3, dword ptr [rip + 0xf8]
00c7336d      0  vfmadd132ps	ymm12, ymm0, ymm8
00c73372      0  vbroadcastss	ymm0, dword ptr [rip + 0xee]
00c7337b      0  vfmadd132ps	ymm12, ymm1, ymm8
00c73380      0  vbroadcastss	ymm1, dword ptr [rip + 0xe4]
00c73389      0  vfmadd132ps	ymm12, ymm2, ymm8
00c7338e      0  vbroadcastss	ymm2, dword ptr [rip + 0xda]
00c73397      0  vfmadd132ps	ymm12, ymm3, ymm8
00c7339c      2  vbroadcastss	ymm3, dword ptr [rip + 0xd0]
00c733a5      0  vfmadd132ps	ymm12, ymm0, ymm8
00c733aa      0  vbroadcastss	ymm0, dword ptr [rip + 0xc6]
00c733b3      0  vmulps	ymm4, ymm4, ymm12
00c733b8      0  vmovaps	ymm12, ymm1
00c733bc      0  vbroadcastss	ymm1, dword ptr [rip + 0xb8]
00c733c5      0  vfmadd132ps	ymm12, ymm2, ymm8
00c733ca      0  vfmadd132ps	ymm12, ymm3, ymm8
00c733cf      1  vfmadd132ps	ymm12, ymm0, ymm8
00c733d4      0  vdivps	ymm4, ymm4, ymm12
00c733d9      0  vaddps	ymm4, ymm4, ymm1
00c733dd      1  vmovaps	ymmword ptr [rdi], ymm4
00c733e1      0  add	rdi, 0x20
00c733e5      0  sub	rsi, 8
00c733e9      0  jne	0xc7330c
00c733ef      0  ldmxcsr	dword ptr [rsp + 4]
00c733f4      0  add	rsp, 8
00c733f8      0  pop	r15
00c733fa      0  pop	r14
00c733fc      0  pop	r13
00c733fe      0  pop	r12
00c73400      0  pop	rbx
00c73401      0  pop	rsi
00c73402      0  pop	rdi
00c73403      0  vmovaps	xmm15, xmmword ptr [rsp + 0x90]
00c7340c      0  vmovaps	xmm14, xmmword ptr [rsp + 0x80]
00c73415      0  vmovaps	xmm13, xmmword ptr [rsp + 0x70]
00c7341b      0  vmovaps	xmm12, xmmword ptr [rsp + 0x60]
00c73421      0  vmovaps	xmm11, xmmword ptr [rsp + 0x50]
00c73427      0  vmovaps	xmm10, xmmword ptr [rsp + 0x40]
00c7342d      0  vmovaps	xmm9, xmmword ptr [rsp + 0x30]
00c73433      0  vmovaps	xmm8, xmmword ptr [rsp + 0x20]
00c73439      0  vmovaps	xmm7, xmmword ptr [rsp + 0x10]
00c7343f      0  vmovaps	xmm6, xmmword ptr [rsp]
00c73444      0  mov	rsp, rbp
00c73447      0  pop	rbp
00c73448      0  ret
