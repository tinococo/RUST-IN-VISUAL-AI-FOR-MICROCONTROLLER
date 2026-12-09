
D:/nyb/b3/neuroyams_lab_fw_idf.elf:     file format elf32-xtensa-le


Disassembly of section .flash.text:

4204f11c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot>:
4204f11c:	03c136        	entry	a1, 0x1e0
4204f11f:	176172        	s32i	a7, a1, 92
4204f122:	436152        	s32i	a5, a1, 0x10c
4204f125:	1c6142        	s32i	a4, a1, 112
4204f128:	038d      	mov.n	a8, a3
4204f12a:	001692        	l16ui	a9, a6, 0
4204f12d:	80a1a2        	movi	a10, 0x180
4204f130:	a1aa      	add.n	a10, a1, a10
4204f132:	00ca32        	addi	a3, a10, 0
4204f135:	40a1a2        	movi	a10, 0x140
4204f138:	a1aa      	add.n	a10, a1, a10
4204f13a:	00cab2        	addi	a11, a10, 0
4204f13d:	0018a2        	l16ui	a10, a8, 0
4204f140:	021a26        	beqi	a10, 1, 4204f146 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2a>
4204f143:	01fb06        	j	4204f933 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x817>
4204f146:	b2e3a1        	l32r	a10, 4203bcd4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xcc> (ffff <UserFrameTotalSize+0xfeff>)
4204f149:	1099a0        	and	a9, a9, a10
4204f14c:	021926        	beqi	a9, 1, 4204f152 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x36>
4204f14f:	01f806        	j	4204f933 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x817>
4204f152:	0318a2        	l16ui	a10, a8, 6
4204f155:	031692        	l16ui	a9, a6, 6
4204f158:	2a61a2        	s32i	a10, a1, 168
4204f15b:	021a97        	beq	a10, a9, 4204f161 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x45>
4204f15e:	01f446        	j	4204f933 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x817>
4204f161:	280292        	l8ui	a9, a2, 40
4204f164:	2902e2        	l8ui	a14, a2, 41
4204f167:	1f6192        	s32i	a9, a1, 124
4204f16a:	829e90        	mull	a9, a14, a9
4204f16d:	02c9b6        	bltui	a9, 32, 4204f173 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x57>
4204f170:	01f6c6        	j	4204f94f <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x833>
4204f173:	2a21a2        	l32i	a10, a1, 168
4204f176:	5afb      	addi.n	a5, a10, 15
4204f178:	b532a1        	l32r	a10, 4203c640 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa38> (1fff0 <UserFrameTotalSize+0x1fef0>)
4204f17b:	10d5a0        	and	a13, a5, a10
4204f17e:	2b0272        	l8ui	a7, a2, 43
4204f181:	0216a2        	l16ui	a10, a6, 4
4204f184:	1461a2        	s32i	a10, a1, 80
4204f187:	aa0b      	addi.n	a10, a10, -1
4204f189:	82aa70        	mull	a10, a10, a7
4204f18c:	caea      	add.n	a12, a10, a14
4204f18e:	2c02a2        	l8ui	a10, a2, 44
4204f191:	2d0242        	l8ui	a4, a2, 45
4204f194:	f1a9      	s32i.n	a10, a1, 60
4204f196:	20a4a0        	or	a10, a4, a10
4204f199:	0218f2        	l16ui	a15, a8, 4
4204f19c:	011882        	l16ui	a8, a8, 2
4204f19f:	316182        	s32i	a8, a1, 196
4204f1a2:	2a0282        	l8ui	a8, a2, 42
4204f1a5:	136182        	s32i	a8, a1, 76
4204f1a8:	180c      	movi.n	a8, 1
4204f1aa:	426182        	s32i	a8, a1, 0x108
4204f1ad:	f80c      	movi.n	a8, 15
4204f1af:	4f61b2        	s32i	a11, a1, 0x13c
4204f1b2:	031a56        	bnez	a10, 4204f1e7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xcb>
4204f1b5:	2e3fc7        	bltu	a15, a12, 4204f1e7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xcb>
4204f1b8:	2a21a2        	l32i	a10, a1, 168
4204f1bb:	289da7        	bne	a13, a10, 4204f1e7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xcb>
4204f1be:	0116a2        	l16ui	a10, a6, 2
4204f1c1:	aa0b      	addi.n	a10, a10, -1
4204f1c3:	1321b2        	l32i	a11, a1, 76
4204f1c6:	82aab0        	mull	a10, a10, a11
4204f1c9:	1f21b2        	l32i	a11, a1, 124
4204f1cc:	aaba      	add.n	a10, a10, a11
4204f1ce:	3121b2        	l32i	a11, a1, 196
4204f1d1:	123ba7        	bltu	a11, a10, 4204f1e7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xcb>
4204f1d4:	1c21a2        	l32i	a10, a1, 112
4204f1d7:	10aa80        	and	a10, a10, a8
4204f1da:	0b0c      	movi.n	a11, 0
4204f1dc:	4261b2        	s32i	a11, a1, 0x108
4204f1df:	041ab7        	beq	a10, a11, 4204f1e7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xcb>
4204f1e2:	1a0c      	movi.n	a10, 1
4204f1e4:	4261a2        	s32i	a10, a1, 0x108
4204f1e7:	8299d0        	mull	a9, a9, a13
4204f1ea:	72a8      	l32i.n	a10, a2, 28
4204f1ec:	4161a2        	s32i	a10, a1, 0x104
4204f1ef:	02ba97        	bgeu	a10, a9, 4204f1f5 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xd9>
4204f1f2:	01d2c6        	j	4204f941 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x825>
4204f1f5:	52a8      	l32i.n	a10, a2, 20
4204f1f7:	2a2192        	l32i	a9, a1, 168
4204f1fa:	3c61a2        	s32i	a10, a1, 240
4204f1fd:	02ba97        	bgeu	a10, a9, 4204f203 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xe7>
4204f200:	01cf46        	j	4204f941 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x825>
4204f203:	12a8      	l32i.n	a10, a2, 4
4204f205:	2a2192        	l32i	a9, a1, 168
4204f208:	3b61a2        	s32i	a10, a1, 236
4204f20b:	02ba97        	bgeu	a10, a9, 4204f211 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0xf5>
4204f20e:	01cbc6        	j	4204f941 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x825>
4204f211:	03bd      	mov.n	a11, a3
4204f213:	4d6152        	s32i	a5, a1, 0x134
4204f216:	4e6172        	s32i	a7, a1, 0x138
4204f219:	065d      	mov.n	a5, a6
4204f21b:	7a2192        	l32i	a9, a1, 0x1e8
4204f21e:	792172        	l32i	a7, a1, 0x1e4
4204f221:	60a070        	neg	a10, a7
4204f224:	103a80        	and	a3, a10, a8
4204f227:	c09930        	sub	a9, a9, a3
4204f22a:	82acd0        	mull	a10, a12, a13
4204f22d:	1f2182        	l32i	a8, a1, 124
4204f230:	4861a2        	s32i	a10, a1, 0x120
4204f233:	828a80        	mull	a8, a10, a8
4204f236:	2d6192        	s32i	a9, a1, 180
4204f239:	043987        	bltu	a9, a8, 4204f241 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x125>
4204f23c:	080c      	movi.n	a8, 0
4204f23e:	000046        	j	4204f243 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x127>
4204f241:	180c      	movi.n	a8, 1
4204f243:	422192        	l32i	a9, a1, 0x108
4204f246:	108980        	and	a8, a9, a8
4204f249:	710856        	bnez	a8, 4204f95d <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x841>
4204f24c:	4b61b2        	s32i	a11, a1, 0x12c
4204f24f:	4c6142        	s32i	a4, a1, 0x130
4204f252:	2b61f2        	s32i	a15, a1, 172
4204f255:	1b61c2        	s32i	a12, a1, 108
4204f258:	6288      	l32i.n	a8, a2, 24
4204f25a:	306182        	s32i	a8, a1, 192
4204f25d:	4288      	l32i.n	a8, a2, 16
4204f25f:	d189      	s32i.n	a8, a1, 52
4204f261:	0288      	l32i.n	a8, a2, 0
4204f263:	c189      	s32i.n	a8, a1, 48
4204f265:	200282        	l8ui	a8, a2, 32
4204f268:	496182        	s32i	a8, a1, 0x124
4204f26b:	2e0282        	l8ui	a8, a2, 46
4204f26e:	4a6182        	s32i	a8, a1, 0x128
4204f271:	2f0282        	l8ui	a8, a2, 47
4204f274:	476182        	s32i	a8, a1, 0x11c
4204f277:	40a182        	movi	a8, 0x140
4204f27a:	818a      	add.n	a8, a1, a8
4204f27c:	00c8a2        	addi	a10, a8, 0
4204f27f:	060c      	movi.n	a6, 0
4204f281:	044c      	movi.n	a4, 64
4204f283:	b2c181        	l32r	a8, 4203bd88 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x180> (400011e8 <memset>)
4204f286:	06bd      	mov.n	a11, a6
4204f288:	04cd      	mov.n	a12, a4
4204f28a:	3361d2        	s32i	a13, a1, 204
4204f28d:	3261e2        	s32i	a14, a1, 200
4204f290:	0008e0        	callx8	a8
4204f293:	80a182        	movi	a8, 0x180
4204f296:	818a      	add.n	a8, a1, a8
4204f298:	00c8a2        	addi	a10, a8, 0
4204f29b:	b2bb81        	l32r	a8, 4203bd88 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x180> (400011e8 <memset>)
4204f29e:	06bd      	mov.n	a11, a6
4204f2a0:	04cd      	mov.n	a12, a4
4204f2a2:	0008e0        	callx8	a8
4204f2a5:	3221f2        	l32i	a15, a1, 200
4204f2a8:	3321e2        	l32i	a14, a1, 204
4204f2ab:	011582        	l16ui	a8, a5, 2
4204f2ae:	7189      	s32i.n	a8, a1, 28
4204f2b0:	603816        	beqz	a8, 4204f8b7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x79b>
4204f2b3:	4d2182        	l32i	a8, a1, 0x134
4204f2b6:	418480        	srli	a8, a8, 4
4204f2b9:	1a6182        	s32i	a8, a1, 104
4204f2bc:	180c      	movi.n	a8, 1
4204f2be:	089d      	mov.n	a9, a8
4204f2c0:	1f21a2        	l32i	a10, a1, 124
4204f2c3:	019a67        	bne	a10, a6, 4204f2c8 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x1ac>
4204f2c6:	069d      	mov.n	a9, a6
4204f2c8:	4b21a2        	l32i	a10, a1, 0x12c
4204f2cb:	20caa2        	addi	a10, a10, 32
4204f2ce:	4561a2        	s32i	a10, a1, 0x114
4204f2d1:	4f21a2        	l32i	a10, a1, 0x13c
4204f2d4:	20caa2        	addi	a10, a10, 32
4204f2d7:	4461a2        	s32i	a10, a1, 0x110
4204f2da:	7821a2        	l32i	a10, a1, 0x1e0
4204f2dd:	3961a2        	s32i	a10, a1, 228
4204f2e0:	fa1c      	movi.n	a10, 31
4204f2e2:	3861a2        	s32i	a10, a1, 224
4204f2e5:	a73a      	add.n	a10, a7, a3
4204f2e7:	2c61a2        	s32i	a10, a1, 176
4204f2ea:	4921a2        	l32i	a10, a1, 0x124
4204f2ed:	60a0a0        	neg	a10, a10
4204f2f0:	2961a2        	s32i	a10, a1, 164
4204f2f3:	4721a2        	l32i	a10, a1, 0x11c
4204f2f6:	23aa00        	sext	a10, a10, 7
4204f2f9:	3761a2        	s32i	a10, a1, 220
4204f2fc:	4a21a2        	l32i	a10, a1, 0x128
4204f2ff:	23aa00        	sext	a10, a10, 7
4204f302:	3661a2        	s32i	a10, a1, 216
4204f305:	4221a2        	l32i	a10, a1, 0x108
4204f308:	1059a0        	and	a5, a9, a10
4204f30b:	2a21a2        	l32i	a10, a1, 168
4204f30e:	142192        	l32i	a9, a1, 80
4204f311:	8299a0        	mull	a9, a9, a10
4204f314:	4199      	s32i.n	a9, a1, 16
4204f316:	2b21c2        	l32i	a12, a1, 172
4204f319:	829ec0        	mull	a9, a14, a12
4204f31c:	406192        	s32i	a9, a1, 0x100
4204f31f:	4e2192        	l32i	a9, a1, 0x138
4204f322:	829e90        	mull	a9, a14, a9
4204f325:	e199      	s32i.n	a9, a1, 56
4204f327:	c09ea0        	sub	a9, a14, a10
4204f32a:	2e6192        	s32i	a9, a1, 184
4204f32d:	829ca0        	mull	a9, a12, a10
4204f330:	1321d2        	l32i	a13, a1, 76
4204f333:	186192        	s32i	a9, a1, 96
4204f336:	8299d0        	mull	a9, a9, a13
4204f339:	3199      	s32i.n	a9, a1, 12
4204f33b:	9a3a      	add.n	a9, a10, a3
4204f33d:	979a      	add.n	a9, a7, a9
4204f33f:	6199      	s32i.n	a9, a1, 24
4204f341:	067d      	mov.n	a7, a6
4204f343:	f1b8      	l32i.n	a11, a1, 60
4204f345:	829bc0        	mull	a9, a11, a12
4204f348:	4c2162        	l32i	a6, a1, 0x130
4204f34b:	996a      	add.n	a9, a9, a6
4204f34d:	c08890        	sub	a8, a8, a9
4204f350:	8288a0        	mull	a8, a8, a10
4204f353:	286182        	s32i	a8, a1, 160
4204f356:	608090        	neg	a8, a9
4204f359:	8298a0        	mull	a9, a8, a10
4204f35c:	1c2182        	l32i	a8, a1, 112
4204f35f:	276192        	s32i	a9, a1, 156
4204f362:	889a      	add.n	a8, a8, a9
4204f364:	266182        	s32i	a8, a1, 152
4204f367:	1a2192        	l32i	a9, a1, 104
4204f36a:	8289f0        	mull	a8, a9, a15
4204f36d:	1188c0        	slli	a8, a8, 4
4204f370:	3f6182        	s32i	a8, a1, 252
4204f373:	8289c0        	mull	a8, a9, a12
4204f376:	8298d0        	mull	a9, a8, a13
4204f379:	1199c0        	slli	a9, a9, 4
4204f37c:	2199      	s32i.n	a9, a1, 8
4204f37e:	9f0b      	addi.n	a9, a15, -1
4204f380:	8299e0        	mull	a9, a9, a14
4204f383:	10c992        	addi	a9, a9, 16
4204f386:	2f6192        	s32i	a9, a1, 188
4204f389:	8288b0        	mull	a8, a8, a11
4204f38c:	1188c0        	slli	a8, a8, 4
4204f38f:	608080        	neg	a8, a8
4204f392:	9189      	s32i.n	a8, a1, 36
4204f394:	608060        	neg	a8, a6
4204f397:	156182        	s32i	a8, a1, 84
4204f39a:	9288      	l32i.n	a8, a2, 36
4204f39c:	356182        	s32i	a8, a1, 212
4204f39f:	2288      	l32i.n	a8, a2, 8
4204f3a1:	166182        	s32i	a8, a1, 88
4204f3a4:	3288      	l32i.n	a8, a2, 12
4204f3a6:	3a6182        	s32i	a8, a1, 232
4204f3a9:	b179      	s32i.n	a7, a1, 44
4204f3ab:	a179      	s32i.n	a7, a1, 40
4204f3ad:	5159      	s32i.n	a5, a1, 20
4204f3af:	8179      	s32i.n	a7, a1, 32
4204f3b1:	140c      	movi.n	a4, 1
4204f3b3:	108540        	and	a8, a5, a4
4204f3b6:	2a2162        	l32i	a6, a1, 168
4204f3b9:	4821d2        	l32i	a13, a1, 0x120
4204f3bc:	346142        	s32i	a4, a1, 208
4204f3bf:	118816        	beqz	a8, 4204f4db <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3bf>
4204f3c2:	132182        	l32i	a8, a1, 76
4204f3c5:	a198      	l32i.n	a9, a1, 40
4204f3c7:	828980        	mull	a8, a9, a8
4204f3ca:	f198      	l32i.n	a9, a1, 60
4204f3cc:	c08890        	sub	a8, a8, a9
4204f3cf:	496182        	s32i	a8, a1, 0x124
4204f3d2:	090c      	movi.n	a9, 0
4204f3d4:	b188      	l32i.n	a8, a1, 44
4204f3d6:	4b6182        	s32i	a8, a1, 0x12c
4204f3d9:	2c2182        	l32i	a8, a1, 176
4204f3dc:	4f6182        	s32i	a8, a1, 0x13c
4204f3df:	6188      	l32i.n	a8, a1, 24
4204f3e1:	4e6182        	s32i	a8, a1, 0x138
4204f3e4:	000a46        	j	4204f411 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2f5>
4204f3e7:	182182        	l32i	a8, a1, 96
4204f3ea:	4b2192        	l32i	a9, a1, 0x12c
4204f3ed:	998a      	add.n	a9, a9, a8
4204f3ef:	4b6192        	s32i	a9, a1, 0x12c
4204f3f2:	4f2182        	l32i	a8, a1, 0x13c
4204f3f5:	88da      	add.n	a8, a8, a13
4204f3f7:	4f6182        	s32i	a8, a1, 0x13c
4204f3fa:	4e2182        	l32i	a8, a1, 0x138
4204f3fd:	88da      	add.n	a8, a8, a13
4204f3ff:	4e6182        	s32i	a8, a1, 0x138
4204f402:	1f2182        	l32i	a8, a1, 124
4204f405:	342142        	l32i	a4, a1, 208
4204f408:	4a2192        	l32i	a9, a1, 0x128
4204f40b:	029987        	bne	a9, a8, 4204f411 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2f5>
4204f40e:	003246        	j	4204f4db <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3bf>
4204f411:	098d      	mov.n	a8, a9
4204f413:	82a8d0        	mull	a10, a8, a13
4204f416:	781b      	addi.n	a7, a8, 1
4204f418:	82b7d0        	mull	a11, a7, a13
4204f41b:	02bba7        	bgeu	a11, a10, 4204f421 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x305>
4204f41e:	014146        	j	4204f927 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x80b>
4204f421:	2d2192        	l32i	a9, a1, 180
4204f424:	02b9b7        	bgeu	a9, a11, 4204f42a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x30e>
4204f427:	013f06        	j	4204f927 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x80b>
4204f42a:	4a6172        	s32i	a7, a1, 0x128
4204f42d:	1b2192        	l32i	a9, a1, 108
4204f430:	fb3916        	beqz	a9, 4204f3e7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2cb>
4204f433:	492192        	l32i	a9, a1, 0x124
4204f436:	889a      	add.n	a8, a8, a9
4204f438:	4d6182        	s32i	a8, a1, 0x134
4204f43b:	020c      	movi.n	a2, 0
4204f43d:	1b2172        	l32i	a7, a1, 108
4204f440:	152132        	l32i	a3, a1, 84
4204f443:	4b2152        	l32i	a5, a1, 0x12c
4204f446:	4c6122        	s32i	a2, a1, 0x130
4204f449:	000d06        	j	4204f481 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x365>
4204f44c:	02be67        	bgeu	a14, a6, 4204f452 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x336>
4204f44f:	012dc6        	j	4204f90a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7ee>
4204f452:	b24d81        	l32r	a8, 4203bd88 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x180> (400011e8 <memset>)
4204f455:	2921b2        	l32i	a11, a1, 164
4204f458:	06cd      	mov.n	a12, a6
4204f45a:	0008e0        	callx8	a8
4204f45d:	4e2182        	l32i	a8, a1, 0x138
4204f460:	a82a      	add.n	a10, a8, a2
4204f462:	0b0c      	movi.n	a11, 0
4204f464:	b24981        	l32r	a8, 4203bd88 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x180> (400011e8 <memset>)
4204f467:	2e21c2        	l32i	a12, a1, 184
4204f46a:	0008e0        	callx8	a8
4204f46d:	556a      	add.n	a5, a5, a6
4204f46f:	770b      	addi.n	a7, a7, -1
4204f471:	331b      	addi.n	a3, a3, 1
4204f473:	042d      	mov.n	a2, a4
4204f475:	3321e2        	l32i	a14, a1, 204
4204f478:	3221f2        	l32i	a15, a1, 200
4204f47b:	4821d2        	l32i	a13, a1, 0x120
4204f47e:	f65716        	beqz	a7, 4204f3e7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x2cb>
4204f481:	4e2a      	add.n	a4, a14, a2
4204f483:	0834e7        	bltu	a4, a14, 4204f48f <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x373>
4204f486:	4c2182        	l32i	a8, a1, 0x130
4204f489:	007816        	beqz	a8, 4204f494 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x378>
4204f48c:	010dc6        	j	4204f8c7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7ab>
4204f48f:	180c      	movi.n	a8, 1
4204f491:	432856        	bnez	a8, 4204f8c7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7ab>
4204f494:	02bd47        	bgeu	a13, a4, 4204f49a <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x37e>
4204f497:	010b06        	j	4204f8c7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7ab>
4204f49a:	4f2182        	l32i	a8, a1, 0x13c
4204f49d:	a82a      	add.n	a10, a8, a2
4204f49f:	312182        	l32i	a8, a1, 196
4204f4a2:	4d2192        	l32i	a9, a1, 0x134
4204f4a5:	a3b987        	bgeu	a9, a8, 4204f44c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x330>
4204f4a8:	2b2182        	l32i	a8, a1, 172
4204f4ab:	9db387        	bgeu	a3, a8, 4204f44c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x330>
4204f4ae:	02be67        	bgeu	a14, a6, 4204f4b4 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x398>
4204f4b1:	011286        	j	4204f8ff <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7e3>
4204f4b4:	272182        	l32i	a8, a1, 156
4204f4b7:	885a      	add.n	a8, a8, a5
4204f4b9:	282192        	l32i	a9, a1, 160
4204f4bc:	b95a      	add.n	a11, a9, a5
4204f4be:	02bb87        	bgeu	a11, a8, 4204f4c4 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3a8>
4204f4c1:	011506        	j	4204f919 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7fd>
4204f4c4:	432192        	l32i	a9, a1, 0x10c
4204f4c7:	02b9b7        	bgeu	a9, a11, 4204f4cd <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3b1>
4204f4ca:	0112c6        	j	4204f919 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7fd>
4204f4cd:	262182        	l32i	a8, a1, 152
4204f4d0:	b85a      	add.n	a11, a8, a5
4204f4d2:	b1fd81        	l32r	a8, 4203bcc8 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xc0> (400011f4 <memcpy>)
4204f4d5:	2a2162        	l32i	a6, a1, 168
4204f4d8:	ffdf06        	j	4204f458 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x33c>
4204f4db:	1c2122        	l32i	a2, a1, 112
4204f4de:	142182        	l32i	a8, a1, 80
4204f4e1:	3ac816        	beqz	a8, 4204f891 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x775>
4204f4e4:	080c      	movi.n	a8, 0
4204f4e6:	126182        	s32i	a8, a1, 72
4204f4e9:	8188      	l32i.n	a8, a1, 32
4204f4eb:	116182        	s32i	a8, a1, 68
4204f4ee:	9188      	l32i.n	a8, a1, 36
4204f4f0:	106182        	s32i	a8, a1, 64
4204f4f3:	000946        	j	4204f51c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x400>
4204f4f6:	122192        	l32i	a9, a1, 72
4204f4f9:	991b      	addi.n	a9, a9, 1
4204f4fb:	2a2162        	l32i	a6, a1, 168
4204f4fe:	112182        	l32i	a8, a1, 68
4204f501:	886a      	add.n	a8, a8, a6
4204f503:	116182        	s32i	a8, a1, 68
4204f506:	e188      	l32i.n	a8, a1, 56
4204f508:	1021a2        	l32i	a10, a1, 64
4204f50b:	aa8a      	add.n	a10, a10, a8
4204f50d:	1061a2        	s32i	a10, a1, 64
4204f510:	142182        	l32i	a8, a1, 80
4204f513:	126192        	s32i	a9, a1, 72
4204f516:	029987        	bne	a9, a8, 4204f51c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x400>
4204f519:	00dd06        	j	4204f891 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x775>
4204f51c:	fd6616        	beqz	a6, 4204f4f6 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3da>
4204f51f:	e188      	l32i.n	a8, a1, 56
4204f521:	122192        	l32i	a9, a1, 72
4204f524:	828980        	mull	a8, a9, a8
4204f527:	196182        	s32i	a8, a1, 100
4204f52a:	080c      	movi.n	a8, 0
4204f52c:	d198      	l32i.n	a9, a1, 52
4204f52e:	1e6192        	s32i	a9, a1, 120
4204f531:	c198      	l32i.n	a9, a1, 48
4204f533:	1d6192        	s32i	a9, a1, 116
4204f536:	112192        	l32i	a9, a1, 68
4204f539:	3e6192        	s32i	a9, a1, 248
4204f53c:	102192        	l32i	a9, a1, 64
4204f53f:	226192        	s32i	a9, a1, 136
4204f542:	412192        	l32i	a9, a1, 0x104
4204f545:	216192        	s32i	a9, a1, 132
4204f548:	2a2192        	l32i	a9, a1, 168
4204f54b:	246192        	s32i	a9, a1, 144
4204f54e:	236182        	s32i	a8, a1, 140
4204f551:	089d      	mov.n	a9, a8
4204f553:	001406        	j	4204f5a7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x48b>
4204f556:	1e2182        	l32i	a8, a1, 120
4204f559:	40c882        	addi	a8, a8, 64
4204f55c:	1e6182        	s32i	a8, a1, 120
4204f55f:	1d2182        	l32i	a8, a1, 116
4204f562:	40c882        	addi	a8, a8, 64
4204f565:	1d6182        	s32i	a8, a1, 116
4204f568:	3e2182        	l32i	a8, a1, 248
4204f56b:	10c882        	addi	a8, a8, 16
4204f56e:	3e6182        	s32i	a8, a1, 248
4204f571:	222182        	l32i	a8, a1, 136
4204f574:	10c882        	addi	a8, a8, 16
4204f577:	226182        	s32i	a8, a1, 136
4204f57a:	212182        	l32i	a8, a1, 132
4204f57d:	f0c882        	addi	a8, a8, -16
4204f580:	216182        	s32i	a8, a1, 132
4204f583:	10c442        	addi	a4, a4, 16
4204f586:	236142        	s32i	a4, a1, 140
4204f589:	242182        	l32i	a8, a1, 144
4204f58c:	f0c882        	addi	a8, a8, -16
4204f58f:	246182        	s32i	a8, a1, 144
4204f592:	3321e2        	l32i	a14, a1, 204
4204f595:	3221f2        	l32i	a15, a1, 200
4204f598:	1a2182        	l32i	a8, a1, 104
4204f59b:	342142        	l32i	a4, a1, 208
4204f59e:	252192        	l32i	a9, a1, 148
4204f5a1:	029987        	bne	a9, a8, 4204f5a7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x48b>
4204f5a4:	ffd386        	j	4204f4f6 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x3da>
4204f5a7:	250844        	ee.zero.qacc
4204f5aa:	256192        	s32i	a9, a1, 148
4204f5ad:	1189c0        	slli	a8, a9, 4
4204f5b0:	206182        	s32i	a8, a1, 128
4204f5b3:	1f2182        	l32i	a8, a1, 124
4204f5b6:	0a2816        	beqz	a8, 4204f65c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x540>
4204f5b9:	192182        	l32i	a8, a1, 100
4204f5bc:	202192        	l32i	a9, a1, 128
4204f5bf:	789a      	add.n	a7, a8, a9
4204f5c1:	0a0c      	movi.n	a10, 0
4204f5c3:	1f2162        	l32i	a6, a1, 124
4204f5c6:	222152        	l32i	a5, a1, 136
4204f5c9:	212132        	l32i	a3, a1, 132
4204f5cc:	232182        	l32i	a8, a1, 140
4204f5cf:	000b86        	j	4204f601 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x4e5>
4204f5d2:	3021b2        	l32i	a11, a1, 192
4204f5d5:	bb8a      	add.n	a11, a11, a8
4204f5d7:	9c9a      	add.n	a9, a12, a9
4204f5d9:	0fcd      	mov.n	a12, a15
4204f5db:	8d2e94        	ee.vld.128.xp	q0, a9, a14
4204f5de:	8daeb4        	ee.vld.128.xp	q1, a11, a14
4204f5e1:	1a28c4        	ee.vmulas.s8.qacc	q0, q1
4204f5e4:	ffccc2        	addi	a12, a12, -1
4204f5e7:	ff0c56        	bnez	a12, 4204f5db <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x4bf>
4204f5ea:	342142        	l32i	a4, a1, 208
4204f5ed:	402192        	l32i	a9, a1, 0x100
4204f5f0:	559a      	add.n	a5, a5, a9
4204f5f2:	aada      	add.n	a10, a10, a13
4204f5f4:	3f2192        	l32i	a9, a1, 252
4204f5f7:	c03390        	sub	a3, a3, a9
4204f5fa:	889a      	add.n	a8, a8, a9
4204f5fc:	660b      	addi.n	a6, a6, -1
4204f5fe:	05a616        	beqz	a6, 4204f65c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x540>
4204f601:	422192        	l32i	a9, a1, 0x108
4204f604:	10d940        	and	a13, a9, a4
4204f607:	02cd      	mov.n	a12, a2
4204f609:	4321b2        	l32i	a11, a1, 0x10c
4204f60c:	059d      	mov.n	a9, a5
4204f60e:	020d16        	beqz	a13, 4204f632 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x516>
4204f611:	4821d2        	l32i	a13, a1, 0x120
4204f614:	bdaa      	add.n	a11, a13, a10
4204f616:	049d      	mov.n	a9, a4
4204f618:	013bd7        	bltu	a11, a13, 4204f61d <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x501>
4204f61b:	090c      	movi.n	a9, 0
4204f61d:	2b5956        	bnez	a9, 4204f8d6 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7ba>
4204f620:	2d2192        	l32i	a9, a1, 180
4204f623:	02b9b7        	bgeu	a9, a11, 4204f629 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x50d>
4204f626:	00ab06        	j	4204f8d6 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7ba>
4204f629:	2c2192        	l32i	a9, a1, 176
4204f62c:	c9aa      	add.n	a12, a9, a10
4204f62e:	0dbd      	mov.n	a11, a13
4204f630:	079d      	mov.n	a9, a7
4204f632:	02bb97        	bgeu	a11, a9, 4204f638 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x51c>
4204f635:	00aa46        	j	4204f8e2 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7c6>
4204f638:	4121d2        	l32i	a13, a1, 0x104
4204f63b:	02bd87        	bgeu	a13, a8, 4204f641 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x525>
4204f63e:	00ab46        	j	4204f8ef <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7d3>
4204f641:	4821d2        	l32i	a13, a1, 0x120
4204f644:	fa5f16        	beqz	a15, 4204f5ed <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x4d1>
4204f647:	c0bb90        	sub	a11, a11, a9
4204f64a:	2f2142        	l32i	a4, a1, 188
4204f64d:	02bb47        	bgeu	a11, a4, 4204f653 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x537>
4204f650:	009946        	j	4204f8b9 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x79d>
4204f653:	023347        	bltu	a3, a4, 4204f659 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x53d>
4204f656:	ffde06        	j	4204f5d2 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x4b6>
4204f659:	009706        	j	4204f8b9 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x79d>
4204f65c:	242182        	l32i	a8, a1, 144
4204f65f:	738840        	maxu	a8, a8, a4
4204f662:	091c      	movi.n	a9, 16
4204f664:	476192        	s32i	a9, a1, 0x11c
4204f667:	638890        	minu	a8, a8, a9
4204f66a:	3d6182        	s32i	a8, a1, 244
4204f66d:	252182        	l32i	a8, a1, 148
4204f670:	881b      	addi.n	a8, a8, 1
4204f672:	256182        	s32i	a8, a1, 148
4204f675:	40a182        	movi	a8, 0x140
4204f678:	818a      	add.n	a8, a1, a8
4204f67a:	00c8e2        	addi	a14, a8, 0
4204f67d:	0e8d      	mov.n	a8, a14
4204f67f:	0c0184        	ee.st.qacc_l.l.128.ip	a8, 16
4204f682:	1d0484        	ee.st.qacc_l.h.32.ip	a8, 16
4204f685:	0d0184        	ee.st.qacc_h.l.128.ip	a8, 16
4204f688:	120084        	ee.st.qacc_h.h.32.ip	a8, 0
4204f68b:	80a182        	movi	a8, 0x180
4204f68e:	818a      	add.n	a8, a1, a8
4204f690:	00c862        	addi	a6, a8, 0
4204f693:	120c      	movi.n	a2, 1
4204f695:	466122        	s32i	a2, a1, 0x118
4204f698:	130e82        	l8ui	a8, a14, 19
4204f69b:	018880        	slli	a8, a8, 24
4204f69e:	120e92        	l8ui	a9, a14, 18
4204f6a1:	119900        	slli	a9, a9, 16
4204f6a4:	208980        	or	a8, a9, a8
4204f6a7:	110e92        	l8ui	a9, a14, 17
4204f6aa:	11a980        	slli	a10, a9, 8
4204f6ad:	2088a0        	or	a8, a8, a10
4204f6b0:	218c80        	srai	a8, a8, 12
4204f6b3:	000e92        	l8ui	a9, a14, 0
4204f6b6:	4f6192        	s32i	a9, a1, 0x13c
4204f6b9:	010e92        	l8ui	a9, a14, 1
4204f6bc:	4e6192        	s32i	a9, a1, 0x138
4204f6bf:	040e92        	l8ui	a9, a14, 4
4204f6c2:	4d6192        	s32i	a9, a1, 0x134
4204f6c5:	030e92        	l8ui	a9, a14, 3
4204f6c8:	4c6192        	s32i	a9, a1, 0x130
4204f6cb:	020e92        	l8ui	a9, a14, 2
4204f6ce:	4b6192        	s32i	a9, a1, 0x12c
4204f6d1:	050e92        	l8ui	a9, a14, 5
4204f6d4:	4a6192        	s32i	a9, a1, 0x128
4204f6d7:	060e92        	l8ui	a9, a14, 6
4204f6da:	496192        	s32i	a9, a1, 0x124
4204f6dd:	070e42        	l8ui	a4, a14, 7
4204f6e0:	080ec2        	l8ui	a12, a14, 8
4204f6e3:	090e92        	l8ui	a9, a14, 9
4204f6e6:	0b0eb2        	l8ui	a11, a14, 11
4204f6e9:	0a0e52        	l8ui	a5, a14, 10
4204f6ec:	0c0e32        	l8ui	a3, a14, 12
4204f6ef:	0d0e72        	l8ui	a7, a14, 13
4204f6f2:	0e0ed2        	l8ui	a13, a14, 14
4204f6f5:	0f0ef2        	l8ui	a15, a14, 15
4204f6f8:	100ee2        	l8ui	a14, a14, 16
4204f6fb:	7689      	s32i.n	a8, a6, 28
4204f6fd:	208ae0        	or	a8, a10, a14
4204f700:	01af80        	slli	a10, a15, 24
4204f703:	8e0c      	movi.n	a14, 8
4204f705:	401e00        	ssl	a14
4204f708:	8188a0        	src	a8, a8, a10
4204f70b:	118840        	slli	a8, a8, 12
4204f70e:	218c80        	srai	a8, a8, 12
4204f711:	6689      	s32i.n	a8, a6, 24
4204f713:	118d00        	slli	a8, a13, 16
4204f716:	11a780        	slli	a10, a7, 8
4204f719:	208a80        	or	a8, a10, a8
4204f71c:	208830        	or	a8, a8, a3
4204f71f:	118880        	slli	a8, a8, 8
4204f722:	218c80        	srai	a8, a8, 12
4204f725:	5689      	s32i.n	a8, a6, 20
4204f727:	118500        	slli	a8, a5, 16
4204f72a:	01ab80        	slli	a10, a11, 24
4204f72d:	208a80        	or	a8, a10, a8
4204f730:	4721a2        	l32i	a10, a1, 0x11c
4204f733:	401a00        	ssl	a10
4204f736:	818380        	src	a8, a3, a8
4204f739:	118840        	slli	a8, a8, 12
4204f73c:	218c80        	srai	a8, a8, 12
4204f73f:	4689      	s32i.n	a8, a6, 16
4204f741:	118980        	slli	a8, a9, 8
4204f744:	2088c0        	or	a8, a8, a12
4204f747:	019480        	slli	a9, a4, 24
4204f74a:	4a0c      	movi.n	a10, 4
4204f74c:	401a00        	ssl	a10
4204f74f:	818890        	src	a8, a8, a9
4204f752:	118840        	slli	a8, a8, 12
4204f755:	218c80        	srai	a8, a8, 12
4204f758:	3689      	s32i.n	a8, a6, 12
4204f75a:	492182        	l32i	a8, a1, 0x124
4204f75d:	118800        	slli	a8, a8, 16
4204f760:	4a21a2        	l32i	a10, a1, 0x128
4204f763:	11aa80        	slli	a10, a10, 8
4204f766:	208a80        	or	a8, a10, a8
4204f769:	208890        	or	a8, a8, a9
4204f76c:	1188c0        	slli	a8, a8, 4
4204f76f:	218c80        	srai	a8, a8, 12
4204f772:	2689      	s32i.n	a8, a6, 8
4204f774:	4b2182        	l32i	a8, a1, 0x12c
4204f777:	118800        	slli	a8, a8, 16
4204f77a:	4c2192        	l32i	a9, a1, 0x130
4204f77d:	019980        	slli	a9, a9, 24
4204f780:	209980        	or	a9, a9, a8
4204f783:	ca0c      	movi.n	a10, 12
4204f785:	401a00        	ssl	a10
4204f788:	4d21a2        	l32i	a10, a1, 0x134
4204f78b:	819a90        	src	a9, a10, a9
4204f78e:	119940        	slli	a9, a9, 12
4204f791:	219c90        	srai	a9, a9, 12
4204f794:	1699      	s32i.n	a9, a6, 4
4204f796:	4e2192        	l32i	a9, a1, 0x138
4204f799:	119980        	slli	a9, a9, 8
4204f79c:	4f21a2        	l32i	a10, a1, 0x13c
4204f79f:	2099a0        	or	a9, a9, a10
4204f7a2:	208980        	or	a8, a9, a8
4204f7a5:	118840        	slli	a8, a8, 12
4204f7a8:	218c80        	srai	a8, a8, 12
4204f7ab:	0689      	s32i.n	a8, a6, 0
4204f7ad:	462182        	l32i	a8, a1, 0x118
4204f7b0:	108280        	and	a8, a2, a8
4204f7b3:	020c      	movi.n	a2, 0
4204f7b5:	4421e2        	l32i	a14, a1, 0x110
4204f7b8:	452162        	l32i	a6, a1, 0x114
4204f7bb:	ed9856        	bnez	a8, 4204f698 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x57c>
4204f7be:	1c2122        	l32i	a2, a1, 112
4204f7c1:	2a2182        	l32i	a8, a1, 168
4204f7c4:	232142        	l32i	a4, a1, 140
4204f7c7:	202192        	l32i	a9, a1, 128
4204f7ca:	029987        	bne	a9, a8, 4204f7d0 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x6b4>
4204f7cd:	ff6146        	j	4204f556 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x43a>
4204f7d0:	162182        	l32i	a8, a1, 88
4204f7d3:	984a      	add.n	a9, a8, a4
4204f7d5:	172182        	l32i	a8, a1, 92
4204f7d8:	3e21a2        	l32i	a10, a1, 248
4204f7db:	b8aa      	add.n	a11, a8, a10
4204f7dd:	030c      	movi.n	a3, 0
4204f7df:	80a182        	movi	a8, 0x180
4204f7e2:	818a      	add.n	a8, a1, a8
4204f7e4:	00c872        	addi	a7, a8, 0
4204f7e7:	1e2162        	l32i	a6, a1, 120
4204f7ea:	1d2152        	l32i	a5, a1, 116
4204f7ed:	001586        	j	4204f847 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x72b>
4204f7f0:	831b      	addi.n	a8, a3, 1
4204f7f2:	b2cdc0        	mulsh	a12, a13, a12
4204f7f5:	ccfa      	add.n	a12, a12, a15
4204f7f7:	401a00        	ssl	a10
4204f7fa:	81cce0        	src	a12, a12, a14
4204f7fd:	d93a      	add.n	a13, a9, a3
4204f7ff:	000dd2        	l8ui	a13, a13, 0
4204f802:	ed0b      	addi.n	a14, a13, -1
4204f804:	3821f2        	l32i	a15, a1, 224
4204f807:	10eef0        	and	a14, a14, a15
4204f80a:	401e00        	ssl	a14
4204f80d:	a1aa00        	sll	a10, a10
4204f810:	aaca      	add.n	a10, a10, a12
4204f812:	31cfc0        	srai	a12, a12, 31
4204f815:	aaca      	add.n	a10, a10, a12
4204f817:	10cdf0        	and	a12, a13, a15
4204f81a:	400c00        	ssr	a12
4204f81d:	b1a0a0        	sra	a10, a10
4204f820:	3521c2        	l32i	a12, a1, 212
4204f823:	aaca      	add.n	a10, a10, a12
4204f825:	3621c2        	l32i	a12, a1, 216
4204f828:	53aca0        	max	a10, a12, a10
4204f82b:	3721c2        	l32i	a12, a1, 220
4204f82e:	43aac0        	min	a10, a10, a12
4204f831:	cb3a      	add.n	a12, a11, a3
4204f833:	004ca2        	s8i	a10, a12, 0
4204f836:	664b      	addi.n	a6, a6, 4
4204f838:	554b      	addi.n	a5, a5, 4
4204f83a:	774b      	addi.n	a7, a7, 4
4204f83c:	083d      	mov.n	a3, a8
4204f83e:	3d21a2        	l32i	a10, a1, 244
4204f841:	029a87        	bne	a10, a8, 4204f847 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x72b>
4204f844:	ff4386        	j	4204f556 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x43a>
4204f847:	a43a      	add.n	a10, a4, a3
4204f849:	3c2182        	l32i	a8, a1, 240
4204f84c:	023a87        	bltu	a10, a8, 4204f852 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x736>
4204f84f:	004c06        	j	4204f983 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x867>
4204f852:	3b2182        	l32i	a8, a1, 236
4204f855:	023a87        	bltu	a10, a8, 4204f85b <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x73f>
4204f858:	0046c6        	j	4204f977 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x85b>
4204f85b:	3a2182        	l32i	a8, a1, 232
4204f85e:	023a87        	bltu	a10, a8, 4204f864 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x748>
4204f861:	004a86        	j	4204f98f <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x873>
4204f864:	3e2182        	l32i	a8, a1, 248
4204f867:	a83a      	add.n	a10, a8, a3
4204f869:	392182        	l32i	a8, a1, 228
4204f86c:	023a87        	bltu	a10, a8, 4204f872 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x756>
4204f86f:	003e06        	j	4204f96b <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x84f>
4204f872:	0788      	l32i.n	a8, a7, 0
4204f874:	06a8      	l32i.n	a10, a6, 0
4204f876:	ca8a      	add.n	a12, a10, a8
4204f878:	05d8      	l32i.n	a13, a5, 0
4204f87a:	828dc0        	mull	a8, a13, a12
4204f87d:	b240a1        	l32r	a10, 4203c180 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x578> (40000000 <_heap_end>)
4204f880:	e8aa      	add.n	a14, a8, a10
4204f882:	1a0c      	movi.n	a10, 1
4204f884:	0afd      	mov.n	a15, a10
4204f886:	02be87        	bgeu	a14, a8, 4204f88c <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x770>
4204f889:	ffd8c6        	j	4204f7f0 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x6d4>
4204f88c:	0f0c      	movi.n	a15, 0
4204f88e:	ffd786        	j	4204f7f0 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x6d4>
4204f891:	a1a8      	l32i.n	a10, a1, 40
4204f893:	aa1b      	addi.n	a10, a10, 1
4204f895:	8178      	l32i.n	a7, a1, 32
4204f897:	4188      	l32i.n	a8, a1, 16
4204f899:	778a      	add.n	a7, a7, a8
4204f89b:	2188      	l32i.n	a8, a1, 8
4204f89d:	9198      	l32i.n	a9, a1, 36
4204f89f:	998a      	add.n	a9, a9, a8
4204f8a1:	9199      	s32i.n	a9, a1, 36
4204f8a3:	3188      	l32i.n	a8, a1, 12
4204f8a5:	b198      	l32i.n	a9, a1, 44
4204f8a7:	998a      	add.n	a9, a9, a8
4204f8a9:	b199      	s32i.n	a9, a1, 44
4204f8ab:	7188      	l32i.n	a8, a1, 28
4204f8ad:	5158      	l32i.n	a5, a1, 20
4204f8af:	a1a9      	s32i.n	a10, a1, 40
4204f8b1:	021a87        	beq	a10, a8, 4204f8b7 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x79b>
4204f8b4:	febdc6        	j	4204f3af <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x293>
4204f8b7:	f01d      	retw.n
4204f8b9:	b366a1        	l32r	a10, 4203c654 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa4c> (3c308c00 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx135PESOS+0xa820>)
4204f8bc:	6b5c      	movi.n	a11, 86
4204f8be:	b366c1        	l32r	a12, 4203c658 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa50> (3c308c58 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx135PESOS+0xa878>)
4204f8c1:	b20881        	l32r	a8, 4203c0e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x4dc> (420495c4 <_RNvNtCsbRwKTlsl8Wl_4core9panicking5panic>)
4204f8c4:	0008e0        	callx8	a8
4204f8c7:	0dcd      	mov.n	a12, a13
4204f8c9:	b361d1        	l32r	a13, 4203c650 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa48> (3c2cf3e0 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x1ac>)
4204f8cc:	b12481        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f8cf:	02ad      	mov.n	a10, a2
4204f8d1:	04bd      	mov.n	a11, a4
4204f8d3:	0008e0        	callx8	a8
4204f8d6:	b363d1        	l32r	a13, 4203c664 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa5c> (3c2cf3a0 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x16c>)
4204f8d9:	b12081        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f8dc:	2d21c2        	l32i	a12, a1, 180
4204f8df:	0008e0        	callx8	a8
4204f8e2:	b35fd1        	l32r	a13, 4203c660 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa58> (3c2cf390 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x15c>)
4204f8e5:	b11d81        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f8e8:	09ad      	mov.n	a10, a9
4204f8ea:	0bcd      	mov.n	a12, a11
4204f8ec:	0008e0        	callx8	a8
4204f8ef:	b35bd1        	l32r	a13, 4203c65c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa54> (3c2cf380 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x14c>)
4204f8f2:	b11a91        	l32r	a9, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f8f5:	08ad      	mov.n	a10, a8
4204f8f7:	4121b2        	l32i	a11, a1, 0x104
4204f8fa:	0bcd      	mov.n	a12, a11
4204f8fc:	0009e0        	callx8	a9
4204f8ff:	0a0c      	movi.n	a10, 0
4204f901:	b351d1        	l32r	a13, 4203c648 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa40> (3c2cf3c0 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x18c>)
4204f904:	b11681        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f907:	0001c6        	j	4204f912 <_RINvNtNtCs5l0R2xyAGNA_17neuroyams_kernels10optimizado2dw2dwNtNtB4_8carriles3PieECsksRioYdhEFZ_21neuroyams_modelos_aot+0x7f6>
4204f90a:	0a0c      	movi.n	a10, 0
4204f90c:	b350d1        	l32r	a13, 4203c64c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa44> (3c2cf3d0 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x19c>)
4204f90f:	b11381        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f912:	06bd      	mov.n	a11, a6
4204f914:	0ecd      	mov.n	a12, a14
4204f916:	0008e0        	callx8	a8
4204f919:	b34ad1        	l32r	a13, 4203c644 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa3c> (3c2cf3b0 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x17c>)
4204f91c:	b11091        	l32r	a9, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f91f:	08ad      	mov.n	a10, a8
4204f921:	4321c2        	l32i	a12, a1, 0x10c
4204f924:	0009e0        	callx8	a9
4204f927:	b354d1        	l32r	a13, 4203c678 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa70> (3c2cf3f0 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x1bc>)
4204f92a:	b10c81        	l32r	a8, 4203bd5c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x154> (42049520 <_RNvNtNtCsbRwKTlsl8Wl_4core5slice5index16slice_index_fail>)
4204f92d:	2d21c2        	l32i	a12, a1, 180
4204f930:	0008e0        	callx8	a8
4204f933:	b33fa1        	l32r	a10, 4203c630 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa28> (3c2cf400 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x1cc>)
4204f936:	8b3c      	movi.n	a11, 56
4204f938:	b33fc1        	l32r	a12, 4203c634 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa2c> (3c2cf438 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x204>)
4204f93b:	b1ea81        	l32r	a8, 4203c0e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x4dc> (420495c4 <_RNvNtCsbRwKTlsl8Wl_4core9panicking5panic>)
4204f93e:	0008e0        	callx8	a8
4204f941:	b34fa1        	l32r	a10, 4203c680 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa78> (3c2cf28c <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x58>)
4204f944:	db5c      	movi.n	a11, 93
4204f946:	b34fc1        	l32r	a12, 4203c684 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa7c> (3c2cf2ec <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0xb8>)
4204f949:	b1e681        	l32r	a8, 4203c0e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x4dc> (420495c4 <_RNvNtCsbRwKTlsl8Wl_4core9panicking5panic>)
4204f94c:	0008e0        	callx8	a8
4204f94f:	b33aa1        	l32r	a10, 4203c638 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa30> (3c2cf25c <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x28>)
4204f952:	fb1c      	movi.n	a11, 31
4204f954:	b33ac1        	l32r	a12, 4203c63c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa34> (3c2cf27c <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x48>)
4204f957:	b1e381        	l32r	a8, 4203c0e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x4dc> (420495c4 <_RNvNtCsbRwKTlsl8Wl_4core9panicking5panic>)
4204f95a:	0008e0        	callx8	a8
4204f95d:	b32ea1        	l32r	a10, 4203c618 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa10> (3c2cf2fc <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0xc8>)
4204f960:	2b3c      	movi.n	a11, 50
4204f962:	b346c1        	l32r	a12, 4203c67c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa74> (3c2cf330 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0xfc>)
4204f965:	b1df81        	l32r	a8, 4203c0e4 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x4dc> (420495c4 <_RNvNtCsbRwKTlsl8Wl_4core9panicking5panic>)
4204f968:	0008e0        	callx8	a8
4204f96b:	b342c1        	l32r	a12, 4203c674 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa6c> (3c2cf370 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x13c>)
4204f96e:	b0e681        	l32r	a8, 4203bd08 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x100> (42048c18 <_RNvNtCsbRwKTlsl8Wl_4core9panicking18panic_bounds_check>)
4204f971:	3921b2        	l32i	a11, a1, 228
4204f974:	0008e0        	callx8	a8
4204f977:	b33dc1        	l32r	a12, 4203c66c <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa64> (3c2cf350 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x11c>)
4204f97a:	b0e381        	l32r	a8, 4203bd08 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x100> (42048c18 <_RNvNtCsbRwKTlsl8Wl_4core9panicking18panic_bounds_check>)
4204f97d:	3b21b2        	l32i	a11, a1, 236
4204f980:	0008e0        	callx8	a8
4204f983:	b339c1        	l32r	a12, 4203c668 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa60> (3c2cf340 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x10c>)
4204f986:	b0e081        	l32r	a8, 4203bd08 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x100> (42048c18 <_RNvNtCsbRwKTlsl8Wl_4core9panicking18panic_bounds_check>)
4204f989:	3c21b2        	l32i	a11, a1, 240
4204f98c:	0008e0        	callx8	a8
4204f98f:	b338c1        	l32r	a12, 4203c670 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0xa68> (3c2cf360 <_RNvNtCsksRioYdhEFZ_21neuroyams_modelos_aot9wv_benx133S36+0x12c>)
4204f992:	b0dd81        	l32r	a8, 4203bd08 <_RNvMs_NtCscVU8uxgwIOU_20neuroyams_lab_nucleo6sesionINtB4_6SesionNtCsgQZ0jA1GuTj_21neuroyams_lab_idf_ffi13PlataformaIdfE7memoriaB12_+0x100> (42048c18 <_RNvNtCsbRwKTlsl8Wl_4core9panicking18panic_bounds_check>)
4204f995:	3a21b2        	l32i	a11, a1, 232
4204f998:	0008e0        	callx8	a8
