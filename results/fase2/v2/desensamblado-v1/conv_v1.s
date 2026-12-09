
D:/nyb/b3/neuroyams_lab_fw_idf.elf:     file format elf32-xtensa-le


Disassembly of section .flash.text:

4204e518 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot>:
4204e518:	046136        	entry	a1, 0x230
4204e51b:	136172        	s32i	a7, a1, 76
4204e51e:	386152        	s32i	a5, a1, 224
4204e521:	266142        	s32i	a4, a1, 152
4204e524:	038d      	mov.n	a8, a3
4204e526:	024d      	mov.n	a4, a2
4204e528:	001692        	l16ui	a9, a6, 0
4204e52b:	d0a1a2        	movi	a10, 0x1d0
4204e52e:	a1aa      	add.n	a10, a1, a10
4204e530:	00ca72        	addi	a7, a10, 0
4204e533:	90a1a2        	movi	a10, 0x190
4204e536:	a1aa      	add.n	a10, a1, a10
4204e538:	00ca22        	addi	a2, a10, 0
4204e53b:	0018a2        	l16ui	a10, a8, 0
4204e53e:	021a26        	beqi	a10, 1, 4204e544 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2c>
4204e541:	02dc86        	j	4204f0b7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb9f>
4204e544:	b5e4a1        	l32r	a10, 4203bcd4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xcc> (ffff <UserFrameTotalSize+0xfeff>)
4204e547:	1099a0        	and	a9, a9, a10
4204e54a:	021926        	beqi	a9, 1, 4204e550 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x38>
4204e54d:	02d986        	j	4204f0b7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb9f>
4204e550:	290492        	l8ui	a9, a4, 41
4204e553:	0318d2        	l16ui	a13, a8, 6
4204e556:	82bd90        	mull	a11, a13, a9
4204e559:	2804e2        	l8ui	a14, a4, 40
4204e55c:	82abe0        	mull	a10, a11, a14
4204e55f:	11cac0        	slli	a12, a10, 4
4204e562:	0316f2        	l16ui	a15, a6, 6
4204e565:	affb      	addi.n	a10, a15, 15
4204e567:	41a4a0        	srli	a10, a10, 4
4204e56a:	5361c2        	s32i	a12, a1, 0x14c
4204e56d:	1161a2        	s32i	a10, a1, 68
4204e570:	82aca0        	mull	a10, a12, a10
4204e573:	74c8      	l32i.n	a12, a4, 28
4204e575:	1661c2        	s32i	a12, a1, 88
4204e578:	02bca7        	bgeu	a12, a10, 4204e57e <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x66>
4204e57b:	02c646        	j	4204f098 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb80>
4204e57e:	54a8      	l32i.n	a10, a4, 20
4204e580:	3261a2        	s32i	a10, a1, 200
4204e583:	02baf7        	bgeu	a10, a15, 4204e589 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x71>
4204e586:	02c386        	j	4204f098 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb80>
4204e589:	14a8      	l32i.n	a10, a4, 4
4204e58b:	3161a2        	s32i	a10, a1, 196
4204e58e:	02baf7        	bgeu	a10, a15, 4204e594 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7c>
4204e591:	02c0c6        	j	4204f098 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb80>
4204e594:	1814a2        	l16ui	a10, a4, 48
4204e597:	002a56        	bnez	a10, 4204e59d <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x85>
4204e59a:	02c9c6        	j	4204f0c5 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xbad>
4204e59d:	3961a2        	s32i	a10, a1, 228
4204e5a0:	2161f2        	s32i	a15, a1, 132
4204e5a3:	0218a2        	l16ui	a10, a8, 4
4204e5a6:	011882        	l16ui	a8, a8, 2
4204e5a9:	276182        	s32i	a8, a1, 156
4204e5ac:	2d0432        	l8ui	a3, a4, 45
4204e5af:	2c04c2        	l8ui	a12, a4, 44
4204e5b2:	2b04f2        	l8ui	a15, a4, 43
4204e5b5:	2a0482        	l8ui	a8, a4, 42
4204e5b8:	206182        	s32i	a8, a1, 128
4204e5bb:	021682        	l16ui	a8, a6, 4
4204e5be:	1e6182        	s32i	a8, a1, 120
4204e5c1:	880b      	addi.n	a8, a8, -1
4204e5c3:	6361f2        	s32i	a15, a1, 0x18c
4204e5c6:	8288f0        	mull	a8, a8, a15
4204e5c9:	f89a      	add.n	a15, a8, a9
4204e5cb:	1861c2        	s32i	a12, a1, 96
4204e5ce:	2093c0        	or	a9, a3, a12
4204e5d1:	180c      	movi.n	a8, 1
4204e5d3:	08cd      	mov.n	a12, a8
4204e5d5:	01e956        	bnez	a9, 4204e5f7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xdf>
4204e5d8:	08cd      	mov.n	a12, a8
4204e5da:	193af7        	bltu	a10, a15, 4204e5f7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xdf>
4204e5dd:	011692        	l16ui	a9, a6, 2
4204e5e0:	990b      	addi.n	a9, a9, -1
4204e5e2:	2021c2        	l32i	a12, a1, 128
4204e5e5:	8299c0        	mull	a9, a9, a12
4204e5e8:	99ea      	add.n	a9, a9, a14
4204e5ea:	2721c2        	l32i	a12, a1, 156
4204e5ed:	043c97        	bltu	a12, a9, 4204e5f5 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xdd>
4204e5f0:	0c0c      	movi.n	a12, 0
4204e5f2:	000046        	j	4204e5f7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xdf>
4204e5f5:	1c0c      	movi.n	a12, 1
4204e5f7:	2461a2        	s32i	a10, a1, 144
4204e5fa:	3c61b2        	s32i	a11, a1, 240
4204e5fd:	8e2192        	l32i	a9, a1, 0x238
4204e600:	64a8      	l32i.n	a10, a4, 24
4204e602:	1061a2        	s32i	a10, a1, 64
4204e605:	44a8      	l32i.n	a10, a4, 16
4204e607:	b1a9      	s32i.n	a10, a1, 44
4204e609:	04a8      	l32i.n	a10, a4, 0
4204e60b:	a1a9      	s32i.n	a10, a1, 40
4204e60d:	825fd0        	mull	a5, a15, a13
4204e610:	2a61c2        	s32i	a12, a1, 168
4204e613:	108c80        	and	a8, a12, a8
4204e616:	2004a2        	l8ui	a10, a4, 32
4204e619:	008816        	beqz	a8, 4204e625 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x10d>
4204e61c:	8285e0        	mull	a8, a5, a14
4204e61f:	02b987        	bgeu	a9, a8, 4204e625 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x10d>
4204e622:	02ab46        	j	4204f0d3 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xbbb>
4204e625:	6161a2        	s32i	a10, a1, 0x184
4204e628:	626132        	s32i	a3, a1, 0x188
4204e62b:	5e6122        	s32i	a2, a1, 0x178
4204e62e:	336192        	s32i	a9, a1, 204
4204e631:	2561f2        	s32i	a15, a1, 148
4204e634:	3f61e2        	s32i	a14, a1, 252
4204e637:	1761d2        	s32i	a13, a1, 92
4204e63a:	2e0482        	l8ui	a8, a4, 46
4204e63d:	606182        	s32i	a8, a1, 0x180
4204e640:	2f0482        	l8ui	a8, a4, 47
4204e643:	5f6182        	s32i	a8, a1, 0x17c
4204e646:	90a182        	movi	a8, 0x190
4204e649:	818a      	add.n	a8, a1, a8
4204e64b:	00c8a2        	addi	a10, a8, 0
4204e64e:	030c      	movi.n	a3, 0
4204e650:	024c      	movi.n	a2, 64
4204e652:	b5cd81        	l32r	a8, 4203bd88 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x180> (400011e8 <memset>)
4204e655:	03bd      	mov.n	a11, a3
4204e657:	02cd      	mov.n	a12, a2
4204e659:	0008e0        	callx8	a8
4204e65c:	d0a182        	movi	a8, 0x1d0
4204e65f:	818a      	add.n	a8, a1, a8
4204e661:	00c8a2        	addi	a10, a8, 0
4204e664:	b5c981        	l32r	a8, 4203bd88 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x180> (400011e8 <memset>)
4204e667:	03bd      	mov.n	a11, a3
4204e669:	02cd      	mov.n	a12, a2
4204e66b:	0008e0        	callx8	a8
4204e66e:	011682        	l16ui	a8, a6, 2
4204e671:	05cd      	mov.n	a12, a5
4204e673:	9189      	s32i.n	a8, a1, 36
4204e675:	002856        	bnez	a8, 4204e67b <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x163>
4204e678:	026b06        	j	4204f028 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb10>
4204e67b:	180c      	movi.n	a8, 1
4204e67d:	089d      	mov.n	a9, a8
4204e67f:	3f21a2        	l32i	a10, a1, 252
4204e682:	019a37        	bne	a10, a3, 4204e687 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x16f>
4204e685:	039d      	mov.n	a9, a3
4204e687:	20c7a2        	addi	a10, a7, 32
4204e68a:	5761a2        	s32i	a10, a1, 0x15c
4204e68d:	5e21a2        	l32i	a10, a1, 0x178
4204e690:	20caa2        	addi	a10, a10, 32
4204e693:	5661a2        	s32i	a10, a1, 0x158
4204e696:	8d21a2        	l32i	a10, a1, 0x234
4204e699:	2861a2        	s32i	a10, a1, 160
4204e69c:	8c21a2        	l32i	a10, a1, 0x230
4204e69f:	2f61a2        	s32i	a10, a1, 188
4204e6a2:	6121a2        	l32i	a10, a1, 0x184
4204e6a5:	60a0a0        	neg	a10, a10
4204e6a8:	3761a2        	s32i	a10, a1, 220
4204e6ab:	5f21a2        	l32i	a10, a1, 0x17c
4204e6ae:	23aa00        	sext	a10, a10, 7
4204e6b1:	2e61a2        	s32i	a10, a1, 184
4204e6b4:	6021a2        	l32i	a10, a1, 0x180
4204e6b7:	23aa00        	sext	a10, a10, 7
4204e6ba:	2d61a2        	s32i	a10, a1, 180
4204e6bd:	2a21a2        	l32i	a10, a1, 168
4204e6c0:	10d9a0        	and	a13, a9, a10
4204e6c3:	212192        	l32i	a9, a1, 132
4204e6c6:	1e21a2        	l32i	a10, a1, 120
4204e6c9:	829a90        	mull	a9, a10, a9
4204e6cc:	4199      	s32i.n	a9, a1, 16
4204e6ce:	1721a2        	l32i	a10, a1, 92
4204e6d1:	2421b2        	l32i	a11, a1, 144
4204e6d4:	829ab0        	mull	a9, a10, a11
4204e6d7:	366192        	s32i	a9, a1, 216
4204e6da:	632192        	l32i	a9, a1, 0x18c
4204e6dd:	829a90        	mull	a9, a10, a9
4204e6e0:	7199      	s32i.n	a9, a1, 28
4204e6e2:	202192        	l32i	a9, a1, 128
4204e6e5:	8299b0        	mull	a9, a9, a11
4204e6e8:	8299a0        	mull	a9, a9, a10
4204e6eb:	3199      	s32i.n	a9, a1, 12
4204e6ed:	182192        	l32i	a9, a1, 96
4204e6f0:	8299b0        	mull	a9, a9, a11
4204e6f3:	6221b2        	l32i	a11, a1, 0x188
4204e6f6:	99ba      	add.n	a9, a9, a11
4204e6f8:	c08890        	sub	a8, a8, a9
4204e6fb:	8288a0        	mull	a8, a8, a10
4204e6fe:	f189      	s32i.n	a8, a1, 60
4204e700:	608090        	neg	a8, a9
4204e703:	8288a0        	mull	a8, a8, a10
4204e706:	e189      	s32i.n	a8, a1, 56
4204e708:	6080b0        	neg	a8, a11
4204e70b:	226182        	s32i	a8, a1, 136
4204e70e:	9488      	l32i.n	a8, a4, 36
4204e710:	2c6182        	s32i	a8, a1, 176
4204e713:	2488      	l32i.n	a8, a4, 8
4204e715:	2b6182        	s32i	a8, a1, 172
4204e718:	3488      	l32i.n	a8, a4, 12
4204e71a:	306182        	s32i	a8, a1, 192
4204e71d:	516132        	s32i	a3, a1, 0x144
4204e720:	506132        	s32i	a3, a1, 0x140
4204e723:	4f6132        	s32i	a3, a1, 0x13c
4204e726:	4e6132        	s32i	a3, a1, 0x138
4204e729:	4d6132        	s32i	a3, a1, 0x134
4204e72c:	4c6132        	s32i	a3, a1, 0x130
4204e72f:	4b6132        	s32i	a3, a1, 0x12c
4204e732:	4a6132        	s32i	a3, a1, 0x128
4204e735:	496132        	s32i	a3, a1, 0x124
4204e738:	486132        	s32i	a3, a1, 0x120
4204e73b:	476132        	s32i	a3, a1, 0x11c
4204e73e:	466132        	s32i	a3, a1, 0x118
4204e741:	456132        	s32i	a3, a1, 0x114
4204e744:	446132        	s32i	a3, a1, 0x110
4204e747:	436132        	s32i	a3, a1, 0x10c
4204e74a:	426132        	s32i	a3, a1, 0x108
4204e74d:	039d      	mov.n	a9, a3
4204e74f:	3a61c2        	s32i	a12, a1, 232
4204e752:	51d9      	s32i.n	a13, a1, 20
4204e754:	126132        	s32i	a3, a1, 72
4204e757:	202182        	l32i	a8, a1, 128
4204e75a:	8199      	s32i.n	a9, a1, 32
4204e75c:	828980        	mull	a8, a9, a8
4204e75f:	182192        	l32i	a9, a1, 96
4204e762:	c08890        	sub	a8, a8, a9
4204e765:	346182        	s32i	a8, a1, 208
4204e768:	180c      	movi.n	a8, 1
4204e76a:	3b6182        	s32i	a8, a1, 236
4204e76d:	108d80        	and	a8, a13, a8
4204e770:	172172        	l32i	a7, a1, 92
4204e773:	0ec816        	beqz	a8, 4204e863 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x34b>
4204e776:	090c      	movi.n	a9, 0
4204e778:	f188      	l32i.n	a8, a1, 60
4204e77a:	626182        	s32i	a8, a1, 0x188
4204e77d:	e188      	l32i.n	a8, a1, 56
4204e77f:	636182        	s32i	a8, a1, 0x18c
4204e782:	282162        	l32i	a6, a1, 160
4204e785:	000c46        	j	4204e7ba <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2a2>
4204e788:	282182        	l32i	a8, a1, 160
4204e78b:	a8aa      	add.n	a10, a8, a10
4204e78d:	b57e81        	l32r	a8, 4203bd88 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x180> (400011e8 <memset>)
4204e790:	3721b2        	l32i	a11, a1, 220
4204e793:	0008e0        	callx8	a8
4204e796:	3a21c2        	l32i	a12, a1, 232
4204e799:	362182        	l32i	a8, a1, 216
4204e79c:	622192        	l32i	a9, a1, 0x188
4204e79f:	998a      	add.n	a9, a9, a8
4204e7a1:	626192        	s32i	a9, a1, 0x188
4204e7a4:	632192        	l32i	a9, a1, 0x18c
4204e7a7:	998a      	add.n	a9, a9, a8
4204e7a9:	636192        	s32i	a9, a1, 0x18c
4204e7ac:	66ca      	add.n	a6, a6, a12
4204e7ae:	3f2182        	l32i	a8, a1, 252
4204e7b1:	5f2192        	l32i	a9, a1, 0x17c
4204e7b4:	029987        	bne	a9, a8, 4204e7ba <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2a2>
4204e7b7:	002a06        	j	4204e863 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x34b>
4204e7ba:	098d      	mov.n	a8, a9
4204e7bc:	82a8c0        	mull	a10, a8, a12
4204e7bf:	d81b      	addi.n	a13, a8, 1
4204e7c1:	82bdc0        	mull	a11, a13, a12
4204e7c4:	02bba7        	bgeu	a11, a10, 4204e7ca <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2b2>
4204e7c7:	022846        	j	4204f06c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb54>
4204e7ca:	332192        	l32i	a9, a1, 204
4204e7cd:	02b9b7        	bgeu	a9, a11, 4204e7d3 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2bb>
4204e7d0:	022606        	j	4204f06c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb54>
4204e7d3:	5f61d2        	s32i	a13, a1, 0x17c
4204e7d6:	342192        	l32i	a9, a1, 208
4204e7d9:	889a      	add.n	a8, a8, a9
4204e7db:	272192        	l32i	a9, a1, 156
4204e7de:	a6b897        	bgeu	a8, a9, 4204e788 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x270>
4204e7e1:	242132        	l32i	a3, a1, 144
4204e7e4:	252182        	l32i	a8, a1, 148
4204e7e7:	fae816        	beqz	a8, 4204e799 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x281>
4204e7ea:	262182        	l32i	a8, a1, 152
4204e7ed:	632192        	l32i	a9, a1, 0x18c
4204e7f0:	889a      	add.n	a8, a8, a9
4204e7f2:	606182        	s32i	a8, a1, 0x180
4204e7f5:	0a0c      	movi.n	a10, 0
4204e7f7:	252152        	l32i	a5, a1, 148
4204e7fa:	222122        	l32i	a2, a1, 136
4204e7fd:	6161a2        	s32i	a10, a1, 0x184
4204e800:	000606        	j	4204e81c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x304>
4204e803:	b56191        	l32r	a9, 4203bd88 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x180> (400011e8 <memset>)
4204e806:	08ad      	mov.n	a10, a8
4204e808:	3721b2        	l32i	a11, a1, 220
4204e80b:	07cd      	mov.n	a12, a7
4204e80d:	0009e0        	callx8	a9
4204e810:	550b      	addi.n	a5, a5, -1
4204e812:	221b      	addi.n	a2, a2, 1
4204e814:	04ad      	mov.n	a10, a4
4204e816:	3a21c2        	l32i	a12, a1, 232
4204e819:	f7c516        	beqz	a5, 4204e799 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x281>
4204e81c:	47aa      	add.n	a4, a7, a10
4204e81e:	083477        	bltu	a4, a7, 4204e82a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x312>
4204e821:	612182        	l32i	a8, a1, 0x184
4204e824:	00a816        	beqz	a8, 4204e832 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x31a>
4204e827:	020706        	j	4204f047 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb2f>
4204e82a:	180c      	movi.n	a8, 1
4204e82c:	002816        	beqz	a8, 4204e832 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x31a>
4204e82f:	020506        	j	4204f047 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb2f>
4204e832:	02bc47        	bgeu	a12, a4, 4204e838 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x320>
4204e835:	020386        	j	4204f047 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb2f>
4204e838:	86aa      	add.n	a8, a6, a10
4204e83a:	c5b237        	bgeu	a2, a3, 4204e803 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2eb>
4204e83d:	622192        	l32i	a9, a1, 0x188
4204e840:	b9aa      	add.n	a11, a9, a10
4204e842:	632192        	l32i	a9, a1, 0x18c
4204e845:	99aa      	add.n	a9, a9, a10
4204e847:	02bb97        	bgeu	a11, a9, 4204e84d <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x335>
4204e84a:	020106        	j	4204f052 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb3a>
4204e84d:	3821c2        	l32i	a12, a1, 224
4204e850:	02bcb7        	bgeu	a12, a11, 4204e856 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x33e>
4204e853:	01fec6        	j	4204f052 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb3a>
4204e856:	602192        	l32i	a9, a1, 0x180
4204e859:	b9aa      	add.n	a11, a9, a10
4204e85b:	b51b91        	l32r	a9, 4203bcc8 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xc0> (400011f4 <memcpy>)
4204e85e:	08ad      	mov.n	a10, a8
4204e860:	ffe9c6        	j	4204e80b <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2f3>
4204e863:	3c2132        	l32i	a3, a1, 240
4204e866:	212122        	l32i	a2, a1, 132
4204e869:	1e2182        	l32i	a8, a1, 120
4204e86c:	786816        	beqz	a8, 4204eff6 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xade>
4204e86f:	342182        	l32i	a8, a1, 208
4204e872:	881b      	addi.n	a8, a8, 1
4204e874:	236182        	s32i	a8, a1, 140
4204e877:	0a0c      	movi.n	a10, 0
4204e879:	132182        	l32i	a8, a1, 76
4204e87c:	d189      	s32i.n	a8, a1, 52
4204e87e:	122182        	l32i	a8, a1, 72
4204e881:	c189      	s32i.n	a8, a1, 48
4204e883:	3f21d2        	l32i	a13, a1, 252
4204e886:	3b2172        	l32i	a7, a1, 236
4204e889:	61a9      	s32i.n	a10, a1, 24
4204e88b:	74b216        	beqz	a2, 4204efda <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xac2>
4204e88e:	7188      	l32i.n	a8, a1, 28
4204e890:	8288a0        	mull	a8, a8, a10
4204e893:	356182        	s32i	a8, a1, 212
4204e896:	b83a      	add.n	a11, a8, a3
4204e898:	080c      	movi.n	a8, 0
4204e89a:	b198      	l32i.n	a9, a1, 44
4204e89c:	1c6192        	s32i	a9, a1, 112
4204e89f:	a198      	l32i.n	a9, a1, 40
4204e8a1:	1b6192        	s32i	a9, a1, 108
4204e8a4:	d198      	l32i.n	a9, a1, 52
4204e8a6:	1a6192        	s32i	a9, a1, 104
4204e8a9:	c198      	l32i.n	a9, a1, 48
4204e8ab:	196192        	s32i	a9, a1, 100
4204e8ae:	1f6122        	s32i	a2, a1, 124
4204e8b1:	1d6182        	s32i	a8, a1, 116
4204e8b4:	089d      	mov.n	a9, a8
4204e8b6:	2961b2        	s32i	a11, a1, 164
4204e8b9:	0011c6        	j	4204e904 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3ec>
4204e8bc:	1c2182        	l32i	a8, a1, 112
4204e8bf:	40c882        	addi	a8, a8, 64
4204e8c2:	1c6182        	s32i	a8, a1, 112
4204e8c5:	1b2182        	l32i	a8, a1, 108
4204e8c8:	40c882        	addi	a8, a8, 64
4204e8cb:	1b6182        	s32i	a8, a1, 108
4204e8ce:	1d2182        	l32i	a8, a1, 116
4204e8d1:	10c882        	addi	a8, a8, 16
4204e8d4:	1d6182        	s32i	a8, a1, 116
4204e8d7:	1a2182        	l32i	a8, a1, 104
4204e8da:	10c882        	addi	a8, a8, 16
4204e8dd:	1a6182        	s32i	a8, a1, 104
4204e8e0:	192182        	l32i	a8, a1, 100
4204e8e3:	10c882        	addi	a8, a8, 16
4204e8e6:	196182        	s32i	a8, a1, 100
4204e8e9:	1f2182        	l32i	a8, a1, 124
4204e8ec:	f0c882        	addi	a8, a8, -16
4204e8ef:	1f6182        	s32i	a8, a1, 124
4204e8f2:	3f21d2        	l32i	a13, a1, 252
4204e8f5:	112182        	l32i	a8, a1, 68
4204e8f8:	3b2172        	l32i	a7, a1, 236
4204e8fb:	142192        	l32i	a9, a1, 80
4204e8fe:	029987        	bne	a9, a8, 4204e904 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3ec>
4204e901:	01b546        	j	4204efda <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xac2>
4204e904:	09ed      	mov.n	a14, a9
4204e906:	532192        	l32i	a9, a1, 0x14c
4204e909:	8289e0        	mull	a8, a9, a14
4204e90c:	ce1b      	addi.n	a12, a14, 1
4204e90e:	8299c0        	mull	a9, a9, a12
4204e911:	02b987        	bgeu	a9, a8, 4204e917 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3ff>
4204e914:	01e3c6        	j	4204f0a7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb8f>
4204e917:	1621a2        	l32i	a10, a1, 88
4204e91a:	02ba97        	bgeu	a10, a9, 4204e920 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x408>
4204e91d:	01e186        	j	4204f0a7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb8f>
4204e920:	1461c2        	s32i	a12, a1, 80
4204e923:	051c      	movi.n	a5, 16
4204e925:	250844        	ee.zero.qacc
4204e928:	8a0c      	movi.n	a10, 8
4204e92a:	490c      	movi.n	a9, 4
4204e92c:	596192        	s32i	a9, a1, 0x164
4204e92f:	c90c      	movi.n	a9, 12
4204e931:	586192        	s32i	a9, a1, 0x160
4204e934:	5b6152        	s32i	a5, a1, 0x16c
4204e937:	5a61a2        	s32i	a10, a1, 0x168
4204e93a:	1561e2        	s32i	a14, a1, 84
4204e93d:	3b9d16        	beqz	a13, 4204ecfa <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7e2>
4204e940:	102192        	l32i	a9, a1, 64
4204e943:	898a      	add.n	a8, a9, a8
4204e945:	406182        	s32i	a8, a1, 0x100
4204e948:	020c      	movi.n	a2, 0
4204e94a:	024d      	mov.n	a4, a2
4204e94c:	02ad      	mov.n	a10, a2
4204e94e:	3921f2        	l32i	a15, a1, 228
4204e951:	000146        	j	4204e95a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x442>
4204e954:	0292d7        	bne	a2, a13, 4204e95a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x442>
4204e957:	00e846        	j	4204ecfc <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7e4>
4204e95a:	02ed      	mov.n	a14, a2
4204e95c:	2a2182        	l32i	a8, a1, 168
4204e95f:	108870        	and	a8, a8, a7
4204e962:	2e1b      	addi.n	a2, a14, 1
4204e964:	022816        	beqz	a8, 4204e98a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x472>
4204e967:	3a2192        	l32i	a9, a1, 232
4204e96a:	828290        	mull	a8, a2, a9
4204e96d:	829e90        	mull	a9, a14, a9
4204e970:	02b897        	bgeu	a8, a9, 4204e976 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x45e>
4204e973:	01c446        	j	4204f088 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb70>
4204e976:	3321b2        	l32i	a11, a1, 204
4204e979:	02bb87        	bgeu	a11, a8, 4204e97f <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x467>
4204e97c:	01c206        	j	4204f088 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb70>
4204e97f:	282182        	l32i	a8, a1, 160
4204e982:	889a      	add.n	a8, a8, a9
4204e984:	3a21c2        	l32i	a12, a1, 232
4204e987:	000a46        	j	4204e9b4 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x49c>
4204e98a:	232182        	l32i	a8, a1, 140
4204e98d:	8e8a      	add.n	a8, a14, a8
4204e98f:	3621b2        	l32i	a11, a1, 216
4204e992:	828b80        	mull	a8, a11, a8
4204e995:	342192        	l32i	a9, a1, 208
4204e998:	9e9a      	add.n	a9, a14, a9
4204e99a:	829b90        	mull	a9, a11, a9
4204e99d:	02b897        	bgeu	a8, a9, 4204e9a3 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x48b>
4204e9a0:	01b506        	j	4204f078 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb60>
4204e9a3:	3821b2        	l32i	a11, a1, 224
4204e9a6:	02bb87        	bgeu	a11, a8, 4204e9ac <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x494>
4204e9a9:	01b2c6        	j	4204f078 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb60>
4204e9ac:	262182        	l32i	a8, a1, 152
4204e9af:	889a      	add.n	a8, a8, a9
4204e9b1:	3621c2        	l32i	a12, a1, 216
4204e9b4:	352192        	l32i	a9, a1, 212
4204e9b7:	2921b2        	l32i	a11, a1, 164
4204e9ba:	02bb97        	bgeu	a11, a9, 4204e9c0 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x4a8>
4204e9bd:	01a7c6        	j	4204f060 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb48>
4204e9c0:	02bcb7        	bgeu	a12, a11, 4204e9c6 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x4ae>
4204e9c3:	01a646        	j	4204f060 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb48>
4204e9c6:	f8a316        	beqz	a3, 4204e954 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x43c>
4204e9c9:	352192        	l32i	a9, a1, 212
4204e9cc:	889a      	add.n	a8, a8, a9
4204e9ce:	416182        	s32i	a8, a1, 0x104
4204e9d1:	828e30        	mull	a8, a14, a3
4204e9d4:	546182        	s32i	a8, a1, 0x150
4204e9d7:	080c      	movi.n	a8, 0
4204e9d9:	3e6182        	s32i	a8, a1, 248
4204e9dc:	08bd      	mov.n	a11, a8
4204e9de:	3d6122        	s32i	a2, a1, 244
4204e9e1:	001ec6        	j	4204ea60 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x548>
4204e9e4:	832182        	l32i	a8, a1, 0x20c
4204e9e7:	426182        	s32i	a8, a1, 0x108
4204e9ea:	822182        	l32i	a8, a1, 0x208
4204e9ed:	436182        	s32i	a8, a1, 0x10c
4204e9f0:	812182        	l32i	a8, a1, 0x204
4204e9f3:	446182        	s32i	a8, a1, 0x110
4204e9f6:	802182        	l32i	a8, a1, 0x200
4204e9f9:	456182        	s32i	a8, a1, 0x114
4204e9fc:	7f2182        	l32i	a8, a1, 0x1fc
4204e9ff:	466182        	s32i	a8, a1, 0x118
4204ea02:	7e2182        	l32i	a8, a1, 0x1f8
4204ea05:	476182        	s32i	a8, a1, 0x11c
4204ea08:	7d2182        	l32i	a8, a1, 0x1f4
4204ea0b:	486182        	s32i	a8, a1, 0x120
4204ea0e:	7c2182        	l32i	a8, a1, 0x1f0
4204ea11:	496182        	s32i	a8, a1, 0x124
4204ea14:	7b2182        	l32i	a8, a1, 0x1ec
4204ea17:	4a6182        	s32i	a8, a1, 0x128
4204ea1a:	7a2182        	l32i	a8, a1, 0x1e8
4204ea1d:	4b6182        	s32i	a8, a1, 0x12c
4204ea20:	792182        	l32i	a8, a1, 0x1e4
4204ea23:	4c6182        	s32i	a8, a1, 0x130
4204ea26:	782182        	l32i	a8, a1, 0x1e0
4204ea29:	4d6182        	s32i	a8, a1, 0x134
4204ea2c:	772182        	l32i	a8, a1, 0x1dc
4204ea2f:	4e6182        	s32i	a8, a1, 0x138
4204ea32:	762182        	l32i	a8, a1, 0x1d8
4204ea35:	4f6182        	s32i	a8, a1, 0x13c
4204ea38:	752182        	l32i	a8, a1, 0x1d4
4204ea3b:	506182        	s32i	a8, a1, 0x140
4204ea3e:	5161a2        	s32i	a10, a1, 0x144
4204ea41:	3c2132        	l32i	a3, a1, 240
4204ea44:	3f21d2        	l32i	a13, a1, 252
4204ea47:	3921f2        	l32i	a15, a1, 228
4204ea4a:	3b2172        	l32i	a7, a1, 236
4204ea4d:	3d2122        	l32i	a2, a1, 244
4204ea50:	5521b2        	l32i	a11, a1, 0x154
4204ea53:	250844        	ee.zero.qacc
4204ea56:	0a0c      	movi.n	a10, 0
4204ea58:	094d      	mov.n	a4, a9
4204ea5a:	023b37        	bltu	a11, a3, 4204ea60 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x548>
4204ea5d:	ffbcc6        	j	4204e954 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x43c>
4204ea60:	0b9d      	mov.n	a9, a11
4204ea62:	c08390        	sub	a8, a3, a9
4204ea65:	c0bfa0        	sub	a11, a15, a10
4204ea68:	636b80        	minu	a6, a11, a8
4204ea6b:	b69a      	add.n	a11, a6, a9
4204ea6d:	078d      	mov.n	a8, a7
4204ea6f:	023b67        	bltu	a11, a6, 4204ea75 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x55d>
4204ea72:	3e2182        	l32i	a8, a1, 248
4204ea75:	5b1856        	bnez	a8, 4204f02a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb12>
4204ea78:	02b3b7        	bgeu	a3, a11, 4204ea7e <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x566>
4204ea7b:	016ac6        	j	4204f02a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb12>
4204ea7e:	5561b2        	s32i	a11, a1, 0x154
4204ea81:	542182        	l32i	a8, a1, 0x150
4204ea84:	898a      	add.n	a8, a9, a8
4204ea86:	11c8c0        	slli	a12, a8, 4
4204ea89:	868a      	add.n	a8, a6, a8
4204ea8b:	11e8c0        	slli	a14, a8, 4
4204ea8e:	02bec7        	bgeu	a14, a12, 4204ea94 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x57c>
4204ea91:	016886        	j	4204f037 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb1f>
4204ea94:	532182        	l32i	a8, a1, 0x14c
4204ea97:	02b8e7        	bgeu	a8, a14, 4204ea9d <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x585>
4204ea9a:	016646        	j	4204f037 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb1f>
4204ea9d:	01a616        	beqz	a6, 4204eabb <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x5a3>
4204eaa0:	412182        	l32i	a8, a1, 0x104
4204eaa3:	889a      	add.n	a8, a8, a9
4204eaa5:	402192        	l32i	a9, a1, 0x100
4204eaa8:	99ca      	add.n	a9, a9, a12
4204eaaa:	06cd      	mov.n	a12, a6
4204eaac:	c50184        	ee.vldbc.8.ip	q0, a8, 1
4204eaaf:	838194        	ee.vld.128.ip	q1, a9, 16
4204eab2:	1a28c4        	ee.vmulas.s8.qacc	q0, q1
4204eab5:	ffccc2        	addi	a12, a12, -1
4204eab8:	ff0c56        	bnez	a12, 4204eaac <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x594>
4204eabb:	0c0c      	movi.n	a12, 0
4204eabd:	180c      	movi.n	a8, 1
4204eabf:	089d      	mov.n	a9, a8
4204eac1:	5521b2        	l32i	a11, a1, 0x154
4204eac4:	0abb37        	bgeu	a11, a3, 4204ead2 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x5ba>
4204eac7:	0cb2d7        	bgeu	a2, a13, 4204ead7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x5bf>
4204eaca:	a6aa      	add.n	a10, a6, a10
4204eacc:	111af7        	beq	a10, a15, 4204eae1 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x5c9>
4204eacf:	ffe1c6        	j	4204ea5a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x542>
4204ead2:	0c9d      	mov.n	a9, a12
4204ead4:	f232d7        	bltu	a2, a13, 4204eaca <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x5b2>
4204ead7:	0c8d      	mov.n	a8, a12
4204ead9:	a6aa      	add.n	a10, a6, a10
4204eadb:	021af7        	beq	a10, a15, 4204eae1 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x5c9>
4204eade:	ffde06        	j	4204ea5a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x542>
4204eae1:	208890        	or	a8, a8, a9
4204eae4:	190c      	movi.n	a9, 1
4204eae6:	5c6192        	s32i	a9, a1, 0x170
4204eae9:	108890        	and	a8, a8, a9
4204eaec:	f6a816        	beqz	a8, 4204ea5a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x542>
4204eaef:	526142        	s32i	a4, a1, 0x148
4204eaf2:	90a182        	movi	a8, 0x190
4204eaf5:	818a      	add.n	a8, a1, a8
4204eaf7:	00c8f2        	addi	a15, a8, 0
4204eafa:	0f8d      	mov.n	a8, a15
4204eafc:	0c0184        	ee.st.qacc_l.l.128.ip	a8, 16
4204eaff:	1d0484        	ee.st.qacc_l.h.32.ip	a8, 16
4204eb02:	0d0184        	ee.st.qacc_h.l.128.ip	a8, 16
4204eb05:	120084        	ee.st.qacc_h.h.32.ip	a8, 0
4204eb08:	d0a182        	movi	a8, 0x1d0
4204eb0b:	818a      	add.n	a8, a1, a8
4204eb0d:	00c8c2        	addi	a12, a8, 0
4204eb10:	5c21d2        	l32i	a13, a1, 0x170
4204eb13:	130f82        	l8ui	a8, a15, 19
4204eb16:	018880        	slli	a8, a8, 24
4204eb19:	120fb2        	l8ui	a11, a15, 18
4204eb1c:	11bb00        	slli	a11, a11, 16
4204eb1f:	208b80        	or	a8, a11, a8
4204eb22:	110fb2        	l8ui	a11, a15, 17
4204eb25:	119b80        	slli	a9, a11, 8
4204eb28:	208890        	or	a8, a8, a9
4204eb2b:	218c80        	srai	a8, a8, 12
4204eb2e:	000fa2        	l8ui	a10, a15, 0
4204eb31:	6361a2        	s32i	a10, a1, 0x18c
4204eb34:	010fa2        	l8ui	a10, a15, 1
4204eb37:	6261a2        	s32i	a10, a1, 0x188
4204eb3a:	040fa2        	l8ui	a10, a15, 4
4204eb3d:	6161a2        	s32i	a10, a1, 0x184
4204eb40:	030fa2        	l8ui	a10, a15, 3
4204eb43:	6061a2        	s32i	a10, a1, 0x180
4204eb46:	020fa2        	l8ui	a10, a15, 2
4204eb49:	5f61a2        	s32i	a10, a1, 0x17c
4204eb4c:	050fa2        	l8ui	a10, a15, 5
4204eb4f:	5e61a2        	s32i	a10, a1, 0x178
4204eb52:	060fa2        	l8ui	a10, a15, 6
4204eb55:	5d61a2        	s32i	a10, a1, 0x174
4204eb58:	070fb2        	l8ui	a11, a15, 7
4204eb5b:	080f42        	l8ui	a4, a15, 8
4204eb5e:	090f22        	l8ui	a2, a15, 9
4204eb61:	0b0fa2        	l8ui	a10, a15, 11
4204eb64:	0a0f62        	l8ui	a6, a15, 10
4204eb67:	0c0fe2        	l8ui	a14, a15, 12
4204eb6a:	0d0f52        	l8ui	a5, a15, 13
4204eb6d:	0e0f32        	l8ui	a3, a15, 14
4204eb70:	0f0f72        	l8ui	a7, a15, 15
4204eb73:	100ff2        	l8ui	a15, a15, 16
4204eb76:	7c89      	s32i.n	a8, a12, 28
4204eb78:	2089f0        	or	a8, a9, a15
4204eb7b:	019780        	slli	a9, a7, 24
4204eb7e:	5a21f2        	l32i	a15, a1, 0x168
4204eb81:	401f00        	ssl	a15
4204eb84:	818890        	src	a8, a8, a9
4204eb87:	118840        	slli	a8, a8, 12
4204eb8a:	218c80        	srai	a8, a8, 12
4204eb8d:	6c89      	s32i.n	a8, a12, 24
4204eb8f:	118300        	slli	a8, a3, 16
4204eb92:	119580        	slli	a9, a5, 8
4204eb95:	5b2152        	l32i	a5, a1, 0x16c
4204eb98:	208980        	or	a8, a9, a8
4204eb9b:	2088e0        	or	a8, a8, a14
4204eb9e:	118880        	slli	a8, a8, 8
4204eba1:	218c80        	srai	a8, a8, 12
4204eba4:	5c89      	s32i.n	a8, a12, 20
4204eba6:	118600        	slli	a8, a6, 16
4204eba9:	019a80        	slli	a9, a10, 24
4204ebac:	208980        	or	a8, a9, a8
4204ebaf:	401500        	ssl	a5
4204ebb2:	818e80        	src	a8, a14, a8
4204ebb5:	118840        	slli	a8, a8, 12
4204ebb8:	218c80        	srai	a8, a8, 12
4204ebbb:	4c89      	s32i.n	a8, a12, 16
4204ebbd:	118280        	slli	a8, a2, 8
4204ebc0:	208840        	or	a8, a8, a4
4204ebc3:	019b80        	slli	a9, a11, 24
4204ebc6:	5921a2        	l32i	a10, a1, 0x164
4204ebc9:	401a00        	ssl	a10
4204ebcc:	818890        	src	a8, a8, a9
4204ebcf:	118840        	slli	a8, a8, 12
4204ebd2:	218c80        	srai	a8, a8, 12
4204ebd5:	3c89      	s32i.n	a8, a12, 12
4204ebd7:	5d2182        	l32i	a8, a1, 0x174
4204ebda:	118800        	slli	a8, a8, 16
4204ebdd:	5e21a2        	l32i	a10, a1, 0x178
4204ebe0:	11aa80        	slli	a10, a10, 8
4204ebe3:	208a80        	or	a8, a10, a8
4204ebe6:	208890        	or	a8, a8, a9
4204ebe9:	1188c0        	slli	a8, a8, 4
4204ebec:	218c80        	srai	a8, a8, 12
4204ebef:	2c89      	s32i.n	a8, a12, 8
4204ebf1:	5f2182        	l32i	a8, a1, 0x17c
4204ebf4:	118800        	slli	a8, a8, 16
4204ebf7:	602192        	l32i	a9, a1, 0x180
4204ebfa:	019980        	slli	a9, a9, 24
4204ebfd:	209980        	or	a9, a9, a8
4204ec00:	5821a2        	l32i	a10, a1, 0x160
4204ec03:	401a00        	ssl	a10
4204ec06:	6121a2        	l32i	a10, a1, 0x184
4204ec09:	819a90        	src	a9, a10, a9
4204ec0c:	119940        	slli	a9, a9, 12
4204ec0f:	219c90        	srai	a9, a9, 12
4204ec12:	1c99      	s32i.n	a9, a12, 4
4204ec14:	622192        	l32i	a9, a1, 0x188
4204ec17:	119980        	slli	a9, a9, 8
4204ec1a:	6321a2        	l32i	a10, a1, 0x18c
4204ec1d:	2099a0        	or	a9, a9, a10
4204ec20:	208980        	or	a8, a9, a8
4204ec23:	118840        	slli	a8, a8, 12
4204ec26:	218c80        	srai	a8, a8, 12
4204ec29:	0c89      	s32i.n	a8, a12, 0
4204ec2b:	5c2182        	l32i	a8, a1, 0x170
4204ec2e:	108d80        	and	a8, a13, a8
4204ec31:	0d0c      	movi.n	a13, 0
4204ec33:	5621f2        	l32i	a15, a1, 0x158
4204ec36:	5721c2        	l32i	a12, a1, 0x15c
4204ec39:	ed6856        	bnez	a8, 4204eb13 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x5fb>
4204ec3c:	190c      	movi.n	a9, 1
4204ec3e:	522182        	l32i	a8, a1, 0x148
4204ec41:	108890        	and	a8, a8, a9
4204ec44:	7421a2        	l32i	a10, a1, 0x1d0
4204ec47:	d99816        	beqz	a8, 4204e9e4 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x4cc>
4204ec4a:	832182        	l32i	a8, a1, 0x20c
4204ec4d:	4221b2        	l32i	a11, a1, 0x108
4204ec50:	bb8a      	add.n	a11, a11, a8
4204ec52:	4261b2        	s32i	a11, a1, 0x108
4204ec55:	822182        	l32i	a8, a1, 0x208
4204ec58:	4321b2        	l32i	a11, a1, 0x10c
4204ec5b:	bb8a      	add.n	a11, a11, a8
4204ec5d:	4361b2        	s32i	a11, a1, 0x10c
4204ec60:	812182        	l32i	a8, a1, 0x204
4204ec63:	4421b2        	l32i	a11, a1, 0x110
4204ec66:	bb8a      	add.n	a11, a11, a8
4204ec68:	4461b2        	s32i	a11, a1, 0x110
4204ec6b:	802182        	l32i	a8, a1, 0x200
4204ec6e:	4521b2        	l32i	a11, a1, 0x114
4204ec71:	bb8a      	add.n	a11, a11, a8
4204ec73:	4561b2        	s32i	a11, a1, 0x114
4204ec76:	7f2182        	l32i	a8, a1, 0x1fc
4204ec79:	4621b2        	l32i	a11, a1, 0x118
4204ec7c:	bb8a      	add.n	a11, a11, a8
4204ec7e:	4661b2        	s32i	a11, a1, 0x118
4204ec81:	7e2182        	l32i	a8, a1, 0x1f8
4204ec84:	4721b2        	l32i	a11, a1, 0x11c
4204ec87:	bb8a      	add.n	a11, a11, a8
4204ec89:	4761b2        	s32i	a11, a1, 0x11c
4204ec8c:	7d2182        	l32i	a8, a1, 0x1f4
4204ec8f:	4821b2        	l32i	a11, a1, 0x120
4204ec92:	bb8a      	add.n	a11, a11, a8
4204ec94:	4861b2        	s32i	a11, a1, 0x120
4204ec97:	7c2182        	l32i	a8, a1, 0x1f0
4204ec9a:	4921b2        	l32i	a11, a1, 0x124
4204ec9d:	bb8a      	add.n	a11, a11, a8
4204ec9f:	4961b2        	s32i	a11, a1, 0x124
4204eca2:	7b2182        	l32i	a8, a1, 0x1ec
4204eca5:	4a21b2        	l32i	a11, a1, 0x128
4204eca8:	bb8a      	add.n	a11, a11, a8
4204ecaa:	4a61b2        	s32i	a11, a1, 0x128
4204ecad:	7a2182        	l32i	a8, a1, 0x1e8
4204ecb0:	4b21b2        	l32i	a11, a1, 0x12c
4204ecb3:	bb8a      	add.n	a11, a11, a8
4204ecb5:	4b61b2        	s32i	a11, a1, 0x12c
4204ecb8:	792182        	l32i	a8, a1, 0x1e4
4204ecbb:	4c21b2        	l32i	a11, a1, 0x130
4204ecbe:	bb8a      	add.n	a11, a11, a8
4204ecc0:	4c61b2        	s32i	a11, a1, 0x130
4204ecc3:	782182        	l32i	a8, a1, 0x1e0
4204ecc6:	4d21b2        	l32i	a11, a1, 0x134
4204ecc9:	bb8a      	add.n	a11, a11, a8
4204eccb:	4d61b2        	s32i	a11, a1, 0x134
4204ecce:	772182        	l32i	a8, a1, 0x1dc
4204ecd1:	4e21b2        	l32i	a11, a1, 0x138
4204ecd4:	bb8a      	add.n	a11, a11, a8
4204ecd6:	4e61b2        	s32i	a11, a1, 0x138
4204ecd9:	762182        	l32i	a8, a1, 0x1d8
4204ecdc:	4f21b2        	l32i	a11, a1, 0x13c
4204ecdf:	bb8a      	add.n	a11, a11, a8
4204ece1:	4f61b2        	s32i	a11, a1, 0x13c
4204ece4:	752182        	l32i	a8, a1, 0x1d4
4204ece7:	5021b2        	l32i	a11, a1, 0x140
4204ecea:	bb8a      	add.n	a11, a11, a8
4204ecec:	5061b2        	s32i	a11, a1, 0x140
4204ecef:	512182        	l32i	a8, a1, 0x144
4204ecf2:	88aa      	add.n	a8, a8, a10
4204ecf4:	516182        	s32i	a8, a1, 0x144
4204ecf7:	ff5186        	j	4204ea41 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x529>
4204ecfa:	040c      	movi.n	a4, 0
4204ecfc:	526142        	s32i	a4, a1, 0x148
4204ecff:	1f2182        	l32i	a8, a1, 124
4204ed02:	738870        	maxu	a8, a8, a7
4204ed05:	638850        	minu	a8, a8, a5
4204ed08:	556182        	s32i	a8, a1, 0x154
4204ed0b:	90a182        	movi	a8, 0x190
4204ed0e:	818a      	add.n	a8, a1, a8
4204ed10:	00c8a2        	addi	a10, a8, 0
4204ed13:	0a8d      	mov.n	a8, a10
4204ed15:	0c0184        	ee.st.qacc_l.l.128.ip	a8, 16
4204ed18:	1d0484        	ee.st.qacc_l.h.32.ip	a8, 16
4204ed1b:	0d0184        	ee.st.qacc_h.l.128.ip	a8, 16
4204ed1e:	120084        	ee.st.qacc_h.h.32.ip	a8, 0
4204ed21:	d0a182        	movi	a8, 0x1d0
4204ed24:	818a      	add.n	a8, a1, a8
4204ed26:	00c8b2        	addi	a11, a8, 0
4204ed29:	1d0c      	movi.n	a13, 1
4204ed2b:	5c61d2        	s32i	a13, a1, 0x170
4204ed2e:	130a82        	l8ui	a8, a10, 19
4204ed31:	018880        	slli	a8, a8, 24
4204ed34:	120ac2        	l8ui	a12, a10, 18
4204ed37:	11cc00        	slli	a12, a12, 16
4204ed3a:	208c80        	or	a8, a12, a8
4204ed3d:	110ac2        	l8ui	a12, a10, 17
4204ed40:	112c80        	slli	a2, a12, 8
4204ed43:	208820        	or	a8, a8, a2
4204ed46:	218c80        	srai	a8, a8, 12
4204ed49:	000a92        	l8ui	a9, a10, 0
4204ed4c:	636192        	s32i	a9, a1, 0x18c
4204ed4f:	010a92        	l8ui	a9, a10, 1
4204ed52:	626192        	s32i	a9, a1, 0x188
4204ed55:	040a92        	l8ui	a9, a10, 4
4204ed58:	616192        	s32i	a9, a1, 0x184
4204ed5b:	030a92        	l8ui	a9, a10, 3
4204ed5e:	606192        	s32i	a9, a1, 0x180
4204ed61:	020a92        	l8ui	a9, a10, 2
4204ed64:	5f6192        	s32i	a9, a1, 0x17c
4204ed67:	050a92        	l8ui	a9, a10, 5
4204ed6a:	5e6192        	s32i	a9, a1, 0x178
4204ed6d:	060a92        	l8ui	a9, a10, 6
4204ed70:	5d6192        	s32i	a9, a1, 0x174
4204ed73:	070ac2        	l8ui	a12, a10, 7
4204ed76:	080af2        	l8ui	a15, a10, 8
4204ed79:	090a42        	l8ui	a4, a10, 9
4204ed7c:	0b0a92        	l8ui	a9, a10, 11
4204ed7f:	0a0ae2        	l8ui	a14, a10, 10
4204ed82:	0c0a62        	l8ui	a6, a10, 12
4204ed85:	0d0a52        	l8ui	a5, a10, 13
4204ed88:	0e0a32        	l8ui	a3, a10, 14
4204ed8b:	0f0a72        	l8ui	a7, a10, 15
4204ed8e:	100aa2        	l8ui	a10, a10, 16
4204ed91:	7b89      	s32i.n	a8, a11, 28
4204ed93:	2082a0        	or	a8, a2, a10
4204ed96:	01a780        	slli	a10, a7, 24
4204ed99:	5a2172        	l32i	a7, a1, 0x168
4204ed9c:	401700        	ssl	a7
4204ed9f:	8188a0        	src	a8, a8, a10
4204eda2:	118840        	slli	a8, a8, 12
4204eda5:	218c80        	srai	a8, a8, 12
4204eda8:	6b89      	s32i.n	a8, a11, 24
4204edaa:	118300        	slli	a8, a3, 16
4204edad:	11a580        	slli	a10, a5, 8
4204edb0:	208a80        	or	a8, a10, a8
4204edb3:	208860        	or	a8, a8, a6
4204edb6:	118880        	slli	a8, a8, 8
4204edb9:	218c80        	srai	a8, a8, 12
4204edbc:	5b89      	s32i.n	a8, a11, 20
4204edbe:	118e00        	slli	a8, a14, 16
4204edc1:	019980        	slli	a9, a9, 24
4204edc4:	208980        	or	a8, a9, a8
4204edc7:	5b2192        	l32i	a9, a1, 0x16c
4204edca:	401900        	ssl	a9
4204edcd:	818680        	src	a8, a6, a8
4204edd0:	118840        	slli	a8, a8, 12
4204edd3:	218c80        	srai	a8, a8, 12
4204edd6:	4b89      	s32i.n	a8, a11, 16
4204edd8:	118480        	slli	a8, a4, 8
4204eddb:	2088f0        	or	a8, a8, a15
4204edde:	019c80        	slli	a9, a12, 24
4204ede1:	5921a2        	l32i	a10, a1, 0x164
4204ede4:	401a00        	ssl	a10
4204ede7:	818890        	src	a8, a8, a9
4204edea:	118840        	slli	a8, a8, 12
4204eded:	218c80        	srai	a8, a8, 12
4204edf0:	3b89      	s32i.n	a8, a11, 12
4204edf2:	5d2182        	l32i	a8, a1, 0x174
4204edf5:	118800        	slli	a8, a8, 16
4204edf8:	5e21a2        	l32i	a10, a1, 0x178
4204edfb:	11aa80        	slli	a10, a10, 8
4204edfe:	208a80        	or	a8, a10, a8
4204ee01:	208890        	or	a8, a8, a9
4204ee04:	1188c0        	slli	a8, a8, 4
4204ee07:	218c80        	srai	a8, a8, 12
4204ee0a:	2b89      	s32i.n	a8, a11, 8
4204ee0c:	5f2182        	l32i	a8, a1, 0x17c
4204ee0f:	118800        	slli	a8, a8, 16
4204ee12:	602192        	l32i	a9, a1, 0x180
4204ee15:	019980        	slli	a9, a9, 24
4204ee18:	209980        	or	a9, a9, a8
4204ee1b:	5821a2        	l32i	a10, a1, 0x160
4204ee1e:	401a00        	ssl	a10
4204ee21:	6121a2        	l32i	a10, a1, 0x184
4204ee24:	819a90        	src	a9, a10, a9
4204ee27:	119940        	slli	a9, a9, 12
4204ee2a:	219c90        	srai	a9, a9, 12
4204ee2d:	1b99      	s32i.n	a9, a11, 4
4204ee2f:	622192        	l32i	a9, a1, 0x188
4204ee32:	119980        	slli	a9, a9, 8
4204ee35:	6321a2        	l32i	a10, a1, 0x18c
4204ee38:	2099a0        	or	a9, a9, a10
4204ee3b:	208980        	or	a8, a9, a8
4204ee3e:	118840        	slli	a8, a8, 12
4204ee41:	218c80        	srai	a8, a8, 12
4204ee44:	0b89      	s32i.n	a8, a11, 0
4204ee46:	5c2182        	l32i	a8, a1, 0x170
4204ee49:	108d80        	and	a8, a13, a8
4204ee4c:	0d0c      	movi.n	a13, 0
4204ee4e:	5621a2        	l32i	a10, a1, 0x158
4204ee51:	5721b2        	l32i	a11, a1, 0x15c
4204ee54:	ed6856        	bnez	a8, 4204ed2e <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x816>
4204ee57:	1b0c      	movi.n	a11, 1
4204ee59:	522182        	l32i	a8, a1, 0x148
4204ee5c:	1088b0        	and	a8, a8, a11
4204ee5f:	0af816        	beqz	a8, 4204ef12 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x9fa>
4204ee62:	742182        	l32i	a8, a1, 0x1d0
4204ee65:	512192        	l32i	a9, a1, 0x144
4204ee68:	889a      	add.n	a8, a8, a9
4204ee6a:	746182        	s32i	a8, a1, 0x1d0
4204ee6d:	752182        	l32i	a8, a1, 0x1d4
4204ee70:	502192        	l32i	a9, a1, 0x140
4204ee73:	889a      	add.n	a8, a8, a9
4204ee75:	756182        	s32i	a8, a1, 0x1d4
4204ee78:	762182        	l32i	a8, a1, 0x1d8
4204ee7b:	4f2192        	l32i	a9, a1, 0x13c
4204ee7e:	889a      	add.n	a8, a8, a9
4204ee80:	766182        	s32i	a8, a1, 0x1d8
4204ee83:	772182        	l32i	a8, a1, 0x1dc
4204ee86:	4e2192        	l32i	a9, a1, 0x138
4204ee89:	889a      	add.n	a8, a8, a9
4204ee8b:	776182        	s32i	a8, a1, 0x1dc
4204ee8e:	782182        	l32i	a8, a1, 0x1e0
4204ee91:	4d2192        	l32i	a9, a1, 0x134
4204ee94:	889a      	add.n	a8, a8, a9
4204ee96:	786182        	s32i	a8, a1, 0x1e0
4204ee99:	792182        	l32i	a8, a1, 0x1e4
4204ee9c:	4c2192        	l32i	a9, a1, 0x130
4204ee9f:	889a      	add.n	a8, a8, a9
4204eea1:	796182        	s32i	a8, a1, 0x1e4
4204eea4:	7a2182        	l32i	a8, a1, 0x1e8
4204eea7:	4b2192        	l32i	a9, a1, 0x12c
4204eeaa:	889a      	add.n	a8, a8, a9
4204eeac:	7a6182        	s32i	a8, a1, 0x1e8
4204eeaf:	7b2182        	l32i	a8, a1, 0x1ec
4204eeb2:	4a2192        	l32i	a9, a1, 0x128
4204eeb5:	889a      	add.n	a8, a8, a9
4204eeb7:	7b6182        	s32i	a8, a1, 0x1ec
4204eeba:	7c2182        	l32i	a8, a1, 0x1f0
4204eebd:	492192        	l32i	a9, a1, 0x124
4204eec0:	889a      	add.n	a8, a8, a9
4204eec2:	7c6182        	s32i	a8, a1, 0x1f0
4204eec5:	7d2182        	l32i	a8, a1, 0x1f4
4204eec8:	482192        	l32i	a9, a1, 0x120
4204eecb:	889a      	add.n	a8, a8, a9
4204eecd:	7d6182        	s32i	a8, a1, 0x1f4
4204eed0:	7e2182        	l32i	a8, a1, 0x1f8
4204eed3:	472192        	l32i	a9, a1, 0x11c
4204eed6:	889a      	add.n	a8, a8, a9
4204eed8:	7e6182        	s32i	a8, a1, 0x1f8
4204eedb:	7f2182        	l32i	a8, a1, 0x1fc
4204eede:	462192        	l32i	a9, a1, 0x118
4204eee1:	889a      	add.n	a8, a8, a9
4204eee3:	7f6182        	s32i	a8, a1, 0x1fc
4204eee6:	802182        	l32i	a8, a1, 0x200
4204eee9:	452192        	l32i	a9, a1, 0x114
4204eeec:	889a      	add.n	a8, a8, a9
4204eeee:	806182        	s32i	a8, a1, 0x200
4204eef1:	812182        	l32i	a8, a1, 0x204
4204eef4:	442192        	l32i	a9, a1, 0x110
4204eef7:	889a      	add.n	a8, a8, a9
4204eef9:	816182        	s32i	a8, a1, 0x204
4204eefc:	822182        	l32i	a8, a1, 0x208
4204eeff:	432192        	l32i	a9, a1, 0x10c
4204ef02:	889a      	add.n	a8, a8, a9
4204ef04:	826182        	s32i	a8, a1, 0x208
4204ef07:	832182        	l32i	a8, a1, 0x20c
4204ef0a:	422192        	l32i	a9, a1, 0x108
4204ef0d:	889a      	add.n	a8, a8, a9
4204ef0f:	836182        	s32i	a8, a1, 0x20c
4204ef12:	152182        	l32i	a8, a1, 84
4204ef15:	1188c0        	slli	a8, a8, 4
4204ef18:	3c2132        	l32i	a3, a1, 240
4204ef1b:	212122        	l32i	a2, a1, 132
4204ef1e:	029827        	bne	a8, a2, 4204ef24 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xa0c>
4204ef21:	fe65c6        	j	4204e8bc <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3a4>
4204ef24:	d0a182        	movi	a8, 0x1d0
4204ef27:	818a      	add.n	a8, a1, a8
4204ef29:	00c8c2        	addi	a12, a8, 0
4204ef2c:	1c21d2        	l32i	a13, a1, 112
4204ef2f:	1b21e2        	l32i	a14, a1, 108
4204ef32:	1d2182        	l32i	a8, a1, 116
4204ef35:	1a21f2        	l32i	a15, a1, 104
4204ef38:	192192        	l32i	a9, a1, 100
4204ef3b:	001686        	j	4204ef99 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xa81>
4204ef3e:	b2a7a0        	mulsh	a10, a7, a10
4204ef41:	aa5a      	add.n	a10, a10, a5
4204ef43:	401b00        	ssl	a11
4204ef46:	81aa60        	src	a10, a10, a6
4204ef49:	2b2172        	l32i	a7, a1, 172
4204ef4c:	778a      	add.n	a7, a7, a8
4204ef4e:	000772        	l8ui	a7, a7, 0
4204ef51:	670b      	addi.n	a6, a7, -1
4204ef53:	f51c      	movi.n	a5, 31
4204ef55:	106650        	and	a6, a6, a5
4204ef58:	401600        	ssl	a6
4204ef5b:	a16b00        	sll	a6, a11
4204ef5e:	66aa      	add.n	a6, a6, a10
4204ef60:	31afa0        	srai	a10, a10, 31
4204ef63:	a6aa      	add.n	a10, a6, a10
4204ef65:	107750        	and	a7, a7, a5
4204ef68:	400700        	ssr	a7
4204ef6b:	b1a0a0        	sra	a10, a10
4204ef6e:	2c2172        	l32i	a7, a1, 176
4204ef71:	aa7a      	add.n	a10, a10, a7
4204ef73:	2d2172        	l32i	a7, a1, 180
4204ef76:	53a7a0        	max	a10, a7, a10
4204ef79:	2e2172        	l32i	a7, a1, 184
4204ef7c:	43aa70        	min	a10, a10, a7
4204ef7f:	004fa2        	s8i	a10, a15, 0
4204ef82:	5521a2        	l32i	a10, a1, 0x154
4204ef85:	aa0b      	addi.n	a10, a10, -1
4204ef87:	dd4b      	addi.n	a13, a13, 4
4204ef89:	ee4b      	addi.n	a14, a14, 4
4204ef8b:	881b      	addi.n	a8, a8, 1
4204ef8d:	cc4b      	addi.n	a12, a12, 4
4204ef8f:	ff1b      	addi.n	a15, a15, 1
4204ef91:	991b      	addi.n	a9, a9, 1
4204ef93:	5561a2        	s32i	a10, a1, 0x154
4204ef96:	922a16        	beqz	a10, 4204e8bc <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3a4>
4204ef99:	3221a2        	l32i	a10, a1, 200
4204ef9c:	0238a7        	bltu	a8, a10, 4204efa2 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xa8a>
4204ef9f:	005a06        	j	4204f10b <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xbf3>
4204efa2:	3121a2        	l32i	a10, a1, 196
4204efa5:	0238a7        	bltu	a8, a10, 4204efab <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xa93>
4204efa8:	005446        	j	4204f0fd <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xbe5>
4204efab:	3021a2        	l32i	a10, a1, 192
4204efae:	0238a7        	bltu	a8, a10, 4204efb4 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xa9c>
4204efb1:	004e86        	j	4204f0ef <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xbd7>
4204efb4:	2f21a2        	l32i	a10, a1, 188
4204efb7:	0239a7        	bltu	a9, a10, 4204efbd <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xaa5>
4204efba:	0048c6        	j	4204f0e1 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xbc9>
4204efbd:	0ca8      	l32i.n	a10, a12, 0
4204efbf:	0d78      	l32i.n	a7, a13, 0
4204efc1:	a7aa      	add.n	a10, a7, a10
4204efc3:	0e78      	l32i.n	a7, a14, 0
4204efc5:	8247a0        	mull	a4, a7, a10
4204efc8:	b46e61        	l32r	a6, 4203c180 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x578> (40000000 <_heap_end>)
4204efcb:	646a      	add.n	a6, a4, a6
4204efcd:	0b5d      	mov.n	a5, a11
4204efcf:	02b647        	bgeu	a6, a4, 4204efd5 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xabd>
4204efd2:	ffda06        	j	4204ef3e <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xa26>
4204efd5:	050c      	movi.n	a5, 0
4204efd7:	ffd8c6        	j	4204ef3e <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xa26>
4204efda:	61a8      	l32i.n	a10, a1, 24
4204efdc:	aa1b      	addi.n	a10, a10, 1
4204efde:	d188      	l32i.n	a8, a1, 52
4204efe0:	882a      	add.n	a8, a8, a2
4204efe2:	d189      	s32i.n	a8, a1, 52
4204efe4:	c188      	l32i.n	a8, a1, 48
4204efe6:	882a      	add.n	a8, a8, a2
4204efe8:	c189      	s32i.n	a8, a1, 48
4204efea:	1e2182        	l32i	a8, a1, 120
4204efed:	122192        	l32i	a9, a1, 72
4204eff0:	051a87        	beq	a10, a8, 4204eff9 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xae1>
4204eff3:	fe2486        	j	4204e889 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x371>
4204eff6:	122192        	l32i	a9, a1, 72
4204eff9:	81b8      	l32i.n	a11, a1, 32
4204effb:	bb1b      	addi.n	a11, a11, 1
4204effd:	132182        	l32i	a8, a1, 76
4204f000:	41a8      	l32i.n	a10, a1, 16
4204f002:	88aa      	add.n	a8, a8, a10
4204f004:	136182        	s32i	a8, a1, 76
4204f007:	99aa      	add.n	a9, a9, a10
4204f009:	3188      	l32i.n	a8, a1, 12
4204f00b:	f1a8      	l32i.n	a10, a1, 60
4204f00d:	aa8a      	add.n	a10, a10, a8
4204f00f:	f1a9      	s32i.n	a10, a1, 60
4204f011:	e1a8      	l32i.n	a10, a1, 56
4204f013:	aa8a      	add.n	a10, a10, a8
4204f015:	e1a9      	s32i.n	a10, a1, 56
4204f017:	3a21c2        	l32i	a12, a1, 232
4204f01a:	093d      	mov.n	a3, a9
4204f01c:	0b9d      	mov.n	a9, a11
4204f01e:	9188      	l32i.n	a8, a1, 36
4204f020:	51d8      	l32i.n	a13, a1, 20
4204f022:	021987        	beq	a9, a8, 4204f028 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xb10>
4204f025:	fdcac6        	j	4204e754 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado4conv4convNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x23c>
4204f028:	f01d      	retw.n
4204f02a:	b572d1        	l32r	a13, 4203c5f4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9ec> (3c2cf568 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x334>)
4204f02d:	b34b81        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f030:	09ad      	mov.n	a10, a9
4204f032:	03cd      	mov.n	a12, a3
4204f034:	0008e0        	callx8	a8
4204f037:	b56ed1        	l32r	a13, 4203c5f0 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9e8> (3c2cf558 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x324>)
4204f03a:	b34881        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f03d:	0cad      	mov.n	a10, a12
4204f03f:	0ebd      	mov.n	a11, a14
4204f041:	5321c2        	l32i	a12, a1, 0x14c
4204f044:	0008e0        	callx8	a8
4204f047:	b568d1        	l32r	a13, 4203c5e8 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9e0> (3c2cf5b8 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x384>)
4204f04a:	b34481        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f04d:	04bd      	mov.n	a11, a4
4204f04f:	0008e0        	callx8	a8
4204f052:	b564d1        	l32r	a13, 4203c5e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9dc> (3c2cf5a8 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x374>)
4204f055:	b34181        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f058:	09ad      	mov.n	a10, a9
4204f05a:	3821c2        	l32i	a12, a1, 224
4204f05d:	0008e0        	callx8	a8
4204f060:	b566d1        	l32r	a13, 4203c5f8 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9f0> (3c2cf578 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x344>)
4204f063:	b33e81        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f066:	3521a2        	l32i	a10, a1, 212
4204f069:	0008e0        	callx8	a8
4204f06c:	b56ad1        	l32r	a13, 4203c614 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa0c> (3c2cf5c8 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x394>)
4204f06f:	b33b81        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f072:	3321c2        	l32i	a12, a1, 204
4204f075:	0008e0        	callx8	a8
4204f078:	b55dd1        	l32r	a13, 4203c5ec <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9e4> (3c2cf548 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x314>)
4204f07b:	b338e1        	l32r	a14, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f07e:	09ad      	mov.n	a10, a9
4204f080:	08bd      	mov.n	a11, a8
4204f082:	3821c2        	l32i	a12, a1, 224
4204f085:	000ee0        	callx8	a14
4204f088:	b55dd1        	l32r	a13, 4203c5fc <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9f4> (3c2cf588 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x354>)
4204f08b:	b334e1        	l32r	a14, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f08e:	09ad      	mov.n	a10, a9
4204f090:	08bd      	mov.n	a11, a8
4204f092:	3321c2        	l32i	a12, a1, 204
4204f095:	000ee0        	callx8	a14
4204f098:	b564a1        	l32r	a10, 4203c628 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa20> (3c2cf448 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x214>)
4204f09b:	6fa0b2        	movi	a11, 111
4204f09e:	b563c1        	l32r	a12, 4203c62c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa24> (3c2cf4b8 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x284>)
4204f0a1:	b41081        	l32r	a8, 4203c0e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x4dc> (420495c4 <_RNvNtCsbRwKTlsl8Wl_4core9panicking5panic>)
4204f0a4:	0008e0        	callx8	a8
4204f0a7:	b55ad1        	l32r	a13, 4203c610 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa08> (3c2cf598 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x364>)
4204f0aa:	b32ce1        	l32r	a14, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f0ad:	08ad      	mov.n	a10, a8
4204f0af:	09bd      	mov.n	a11, a9
4204f0b1:	1621c2        	l32i	a12, a1, 88
4204f0b4:	000ee0        	callx8	a14
4204f0b7:	b549a1        	l32r	a10, 4203c5dc <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9d4> (3c2cf5d8 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x3a4>)
4204f0ba:	8b2c      	movi.n	a11, 40
4204f0bc:	b549c1        	l32r	a12, 4203c5e0 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9d8> (3c2cf600 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x3cc>)
4204f0bf:	b40981        	l32r	a8, 4203c0e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x4dc> (420495c4 <_RNvNtCsbRwKTlsl8Wl_4core9panicking5panic>)
4204f0c2:	0008e0        	callx8	a8
4204f0c5:	b556a1        	l32r	a10, 4203c620 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa18> (3c2cf4c8 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x294>)
4204f0c8:	db1c      	movi.n	a11, 29
4204f0ca:	b556c1        	l32r	a12, 4203c624 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa1c> (3c2cf4e8 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x2b4>)
4204f0cd:	b40581        	l32r	a8, 4203c0e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x4dc> (420495c4 <_RNvNtCsbRwKTlsl8Wl_4core9panicking5panic>)
4204f0d0:	0008e0        	callx8	a8
4204f0d3:	b551a1        	l32r	a10, 4203c618 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa10> (3c2cf2fc <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0xc8>)
4204f0d6:	2b3c      	movi.n	a11, 50
4204f0d8:	b551c1        	l32r	a12, 4203c61c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa14> (3c2cf4f8 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x2c4>)
4204f0db:	b40281        	l32r	a8, 4203c0e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x4dc> (420495c4 <_RNvNtCsbRwKTlsl8Wl_4core9panicking5panic>)
4204f0de:	0008e0        	callx8	a8
4204f0e1:	b54ac1        	l32r	a12, 4203c60c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa04> (3c2cf538 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x304>)
4204f0e4:	b30981        	l32r	a8, 4203bd08 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x100> (42048c18 <_RNvNtCsbRwKTlsl8Wl_4core9panicking18panic_bounds_check>)
4204f0e7:	09ad      	mov.n	a10, a9
4204f0e9:	2f21b2        	l32i	a11, a1, 188
4204f0ec:	0008e0        	callx8	a8
4204f0ef:	b546c1        	l32r	a12, 4203c608 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa00> (3c2cf528 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x2f4>)
4204f0f2:	b30591        	l32r	a9, 4203bd08 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x100> (42048c18 <_RNvNtCsbRwKTlsl8Wl_4core9panicking18panic_bounds_check>)
4204f0f5:	08ad      	mov.n	a10, a8
4204f0f7:	3021b2        	l32i	a11, a1, 192
4204f0fa:	0009e0        	callx8	a9
4204f0fd:	b541c1        	l32r	a12, 4203c604 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9fc> (3c2cf518 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x2e4>)
4204f100:	b30291        	l32r	a9, 4203bd08 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x100> (42048c18 <_RNvNtCsbRwKTlsl8Wl_4core9panicking18panic_bounds_check>)
4204f103:	08ad      	mov.n	a10, a8
4204f105:	3121b2        	l32i	a11, a1, 196
4204f108:	0009e0        	callx8	a9
4204f10b:	b53dc1        	l32r	a12, 4203c600 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x9f8> (3c2cf508 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x2d4>)
4204f10e:	b2fe91        	l32r	a9, 4203bd08 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x100> (42048c18 <_RNvNtCsbRwKTlsl8Wl_4core9panicking18panic_bounds_check>)
4204f111:	08ad      	mov.n	a10, a8
4204f113:	3221b2        	l32i	a11, a1, 200
4204f116:	0009e0        	callx8	a9
