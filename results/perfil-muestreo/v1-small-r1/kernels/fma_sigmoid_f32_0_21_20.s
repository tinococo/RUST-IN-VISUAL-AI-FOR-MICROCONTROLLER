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
00c730bf      1  vmovaps	xmmword ptr [rsp + 0x80], xmm14
00c730c8      0  vmovaps	xmmword ptr [rsp + 0x90], xmm15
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
00c730f9      3  cmp	rsi, 0
00c730fd      0  je	0xc733ef
00c73103      0  cmp	rsi, 0x20
00c73107      0  jl	0xc7330c
00c7310d      1  vmovaps	ymm4, ymmword ptr [rdi]
00c73111      4  vmovaps	ymm5, ymmword ptr [rdi + 0x20]
00c73116     75  vmovaps	ymm6, ymmword ptr [rdi + 0x40]
00c7311b     10  vmovaps	ymm7, ymmword ptr [rdi + 0x60]
00c73120     59  vbroadcastss	ymm0, dword ptr [rip + 0x320]
00c73129     12  vbroadcastss	ymm1, dword ptr [rip + 0x31b]
00c73132      1  vbroadcastss	ymm2, dword ptr [rip + 0x316]
00c7313b      5  vbroadcastss	ymm3, dword ptr [rip + 0x311]
00c73144      3  vmaxps	ymm4, ymm4, ymm0
00c73148      6  vmaxps	ymm5, ymm5, ymm0
00c7314c      5  vmaxps	ymm6, ymm6, ymm0
00c73150      6  vmaxps	ymm7, ymm7, ymm0
00c73154      8  vbroadcastss	ymm0, dword ptr [rip + 0x2fc]
00c7315d     20  vminps	ymm4, ymm4, ymm1
00c73161      3  vminps	ymm5, ymm5, ymm1
00c73165      6  vminps	ymm6, ymm6, ymm1
00c73169      6  vminps	ymm7, ymm7, ymm1
00c7316d     12  vbroadcastss	ymm1, dword ptr [rip + 0x2e7]
00c73176      5  vmulps	ymm8, ymm4, ymm4
00c7317a      4  vmulps	ymm9, ymm5, ymm5
00c7317e      1  vmulps	ymm10, ymm6, ymm6
00c73182     15  vmulps	ymm11, ymm7, ymm7
00c73186      5  vmovaps	ymm12, ymm2
00c7318a      5  vmovaps	ymm13, ymm2
00c7318e      4  vmovaps	ymm14, ymm2
00c73192      8  vmovaps	ymm15, ymm2
00c73196      6  vbroadcastss	ymm2, dword ptr [rip + 0x2c2]
00c7319f      9  vfmadd132ps	ymm12, ymm3, ymm8
00c731a4     10  vfmadd132ps	ymm13, ymm3, ymm9
00c731a9     13  vfmadd132ps	ymm14, ymm3, ymm10
00c731ae      4  vfmadd132ps	ymm15, ymm3, ymm11
00c731b3      5  vbroadcastss	ymm3, dword ptr [rip + 0x2a9]
00c731bc      9  vfmadd132ps	ymm12, ymm0, ymm8
00c731c1      4  vfmadd132ps	ymm13, ymm0, ymm9
00c731c6      6  vfmadd132ps	ymm14, ymm0, ymm10
00c731cb     12  vfmadd132ps	ymm15, ymm0, ymm11
00c731d0     10  vbroadcastss	ymm0, dword ptr [rip + 0x290]
00c731d9     10  vfmadd132ps	ymm12, ymm1, ymm8
00c731de      3  vfmadd132ps	ymm13, ymm1, ymm9
00c731e3      6  vfmadd132ps	ymm14, ymm1, ymm10
00c731e8      2  vfmadd132ps	ymm15, ymm1, ymm11
00c731ed      9  vbroadcastss	ymm1, dword ptr [rip + 0x277]
00c731f6      7  vfmadd132ps	ymm12, ymm2, ymm8
00c731fb      9  vfmadd132ps	ymm13, ymm2, ymm9
00c73200     11  vfmadd132ps	ymm14, ymm2, ymm10
00c73205      8  vfmadd132ps	ymm15, ymm2, ymm11
00c7320a      2  vbroadcastss	ymm2, dword ptr [rip + 0x25e]
00c73213      5  vfmadd132ps	ymm12, ymm3, ymm8
00c73218      1  vfmadd132ps	ymm13, ymm3, ymm9
00c7321d     11  vfmadd132ps	ymm14, ymm3, ymm10
00c73222      7  vfmadd132ps	ymm15, ymm3, ymm11
00c73227      9  vbroadcastss	ymm3, dword ptr [rip + 0x245]
00c73230      8  vfmadd132ps	ymm12, ymm0, ymm8
00c73235     17  vfmadd132ps	ymm13, ymm0, ymm9
00c7323a     10  vfmadd132ps	ymm14, ymm0, ymm10
00c7323f     10  vfmadd132ps	ymm15, ymm0, ymm11
00c73244      8  vbroadcastss	ymm0, dword ptr [rip + 0x22c]
00c7324d      7  vmulps	ymm4, ymm4, ymm12
00c73252     10  vmulps	ymm5, ymm5, ymm13
00c73257      9  vmulps	ymm6, ymm6, ymm14
00c7325c     13  vmulps	ymm7, ymm7, ymm15
00c73261     13  vmovaps	ymm12, ymm1
00c73265      1  vmovaps	ymm13, ymm1
00c73269      4  vmovaps	ymm14, ymm1
00c7326d      5  vmovaps	ymm15, ymm1
00c73271      5  vbroadcastss	ymm1, dword ptr [rip + 0x203]
00c7327a      4  vfmadd132ps	ymm12, ymm2, ymm8
00c7327f      8  vfmadd132ps	ymm13, ymm2, ymm9
00c73284      6  vfmadd132ps	ymm14, ymm2, ymm10
00c73289      6  vfmadd132ps	ymm15, ymm2, ymm11
00c7328e      2  vfmadd132ps	ymm12, ymm3, ymm8
00c73293      2  vfmadd132ps	ymm13, ymm3, ymm9
00c73298      7  vfmadd132ps	ymm14, ymm3, ymm10
00c7329d      4  vfmadd132ps	ymm15, ymm3, ymm11
00c732a2     11  vfmadd132ps	ymm12, ymm0, ymm8
00c732a7     18  vfmadd132ps	ymm13, ymm0, ymm9
00c732ac     18  vfmadd132ps	ymm14, ymm0, ymm10
00c732b1     22  vfmadd132ps	ymm15, ymm0, ymm11
00c732b6      7  vdivps	ymm4, ymm4, ymm12
00c732bb    271  vdivps	ymm5, ymm5, ymm13
00c732c0    230  vdivps	ymm6, ymm6, ymm14
00c732c5    125  vdivps	ymm7, ymm7, ymm15
00c732ca     95  vaddps	ymm4, ymm4, ymm1
00c732ce     12  vaddps	ymm5, ymm5, ymm1
00c732d2     28  vaddps	ymm6, ymm6, ymm1
00c732d6     34  vaddps	ymm7, ymm7, ymm1
00c732da     67  vmovaps	ymmword ptr [rdi], ymm4
00c732de      4  vmovaps	ymmword ptr [rdi + 0x20], ymm5
00c732e3      6  vmovaps	ymmword ptr [rdi + 0x40], ymm6
00c732e8      5  vmovaps	ymmword ptr [rdi + 0x60], ymm7
00c732ed      9  add	rdi, 0x80
00c732f4      0  sub	rsi, 0x20
00c732f8      4  cmp	rsi, 0x20
00c732fc      0  jg	0xc7310d
00c73302      0  cmp	rsi, 0
00c73306      0  je	0xc733ef
00c7330c      0  vmovaps	ymm4, ymmword ptr [rdi]
00c73310      0  vbroadcastss	ymm0, dword ptr [rip + 0x130]
00c73319      0  vbroadcastss	ymm1, dword ptr [rip + 0x12b]
00c73322      0  vbroadcastss	ymm2, dword ptr [rip + 0x126]
00c7332b      0  vbroadcastss	ymm3, dword ptr [rip + 0x121]
00c73334      0  vmaxps	ymm4, ymm4, ymm0
00c73338      0  vbroadcastss	ymm0, dword ptr [rip + 0x118]
00c73341      0  vminps	ymm4, ymm4, ymm1
00c73345      1  vbroadcastss	ymm1, dword ptr [rip + 0x10f]
00c7334e      0  vmulps	ymm8, ymm4, ymm4
00c73352      0  vmovaps	ymm12, ymm2
00c73356      0  vbroadcastss	ymm2, dword ptr [rip + 0x102]
00c7335f      0  vfmadd132ps	ymm12, ymm3, ymm8
00c73364      0  vbroadcastss	ymm3, dword ptr [rip + 0xf8]
00c7336d      0  vfmadd132ps	ymm12, ymm0, ymm8
00c73372      0  vbroadcastss	ymm0, dword ptr [rip + 0xee]
00c7337b      0  vfmadd132ps	ymm12, ymm1, ymm8
00c73380      0  vbroadcastss	ymm1, dword ptr [rip + 0xe4]
00c73389      0  vfmadd132ps	ymm12, ymm2, ymm8
00c7338e      0  vbroadcastss	ymm2, dword ptr [rip + 0xda]
00c73397      0  vfmadd132ps	ymm12, ymm3, ymm8
00c7339c      0  vbroadcastss	ymm3, dword ptr [rip + 0xd0]
00c733a5      0  vfmadd132ps	ymm12, ymm0, ymm8
00c733aa      1  vbroadcastss	ymm0, dword ptr [rip + 0xc6]
00c733b3      0  vmulps	ymm4, ymm4, ymm12
00c733b8      0  vmovaps	ymm12, ymm1
00c733bc      0  vbroadcastss	ymm1, dword ptr [rip + 0xb8]
00c733c5      0  vfmadd132ps	ymm12, ymm2, ymm8
00c733ca      0  vfmadd132ps	ymm12, ymm3, ymm8
00c733cf      2  vfmadd132ps	ymm12, ymm0, ymm8
00c733d4      1  vdivps	ymm4, ymm4, ymm12
00c733d9      2  vaddps	ymm4, ymm4, ymm1
00c733dd      0  vmovaps	ymmword ptr [rdi], ymm4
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
