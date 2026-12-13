"""Genera grafos Rust estáticos desde los dos modelos TFLite de conteo."""
import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_aot import (flatbuffer_utils, NOMBRES_OP, NOMBRES_ACT, alinear, greedy_tflm,
                         vidas_tflm, quantize_multiplier, parametros_add, padding_tflm,
                         rango_activacion)

MODELOS = ["upstream/sscma-person-swift-yolo/person_detection_int8.tflite",
           "upstream/tinyengine/assets/detection.tflite"]


def forma(d):
    n,h,w,c = d
    return f"Forma{{n:{n},h:{h},w:{w},c:{c}}}"


class Grafo:
    def __init__(self, ruta, destino, prefijo):
        self.m = flatbuffer_utils.read_model(str(ruta))
        self.sg = self.m.subgraphs[0]
        tensores, _ = vidas_tflm(self.m)
        self.arena, offsets = greedy_tflm([alinear(t["bytes"]) for t in tensores],
            [t["primero"] for t in tensores], [t["ultimo"] for t in tensores])
        self.rangos = {t["id"]:(o,t["bytes"]) for t,o in zip(tensores,offsets)}
        self.destino = destino
        self.prefijo = prefijo
        self.constantes = {}
        self.sha = hashlib.sha256(ruta.read_bytes()).hexdigest()

    def shape(self,i):
        return list(map(int,self.sg.tensors[i].shape))

    def q(self,i):
        q = self.sg.tensors[i].quantization
        return float(q.scale[0]), int(q.zeroPoint[0])

    def data(self,i):
        t = self.sg.tensors[i]
        buf = self.m.buffers[t.buffer].data
        return np.frombuffer(buf,dtype={9:"i1",2:"<i4",0:"<f4",4:"<i8"}[t.type]).reshape(self.shape(i))

    def r(self,i):
        if i not in self.rangos:
            if i not in self.constantes:
                nombre = f"{self.prefijo}-{i}.bin"
                (self.destino/nombre).write_bytes(self.data(i).tobytes())
                self.constantes[i] = f'bytes_i8(include_bytes!("{nombre}"))'
            return self.constantes[i]
        o,n = self.rangos[i]
        return f"leer(a,{o},{n})"

    def w(self,i):
        o,n = self.rangos[i]
        return f"escribir(a,{o},{n})"

    def emitir(self,n,op,ins,outs):
        e,s=ins[0],outs[0]
        fe,fs=self.shape(e),self.shape(s)
        o=op.builtinOptions
        if n not in ("QUANTIZE","DEQUANTIZE","RESIZE_NEAREST_NEIGHBOR","PAD","MAX_POOL_2D",
                     "ADD","CONV_2D","DEPTHWISE_CONV_2D"):
            from ops_swift import emitir
            return emitir(self,n,op,ins,outs)
        r,w=self.r(e),self.w(s)
        if n=="QUANTIZE":
            ss,zs=self.q(s)
            if self.sg.tensors[e].type==0:
                return f"cuantizar({r},{w},{ss}f32,{zs});"
            se,ze=self.q(e)
            m,h=quantize_multiplier(se/ss)
            return f"recuantizar({r},{w},{ze},{zs},{m},{h});"
        se,ze=self.q(e)
        if n=="DEQUANTIZE":
            return f"descuantizar({r},{w},{se}f32,{ze});"
        ss,zs=self.q(s)
        if n=="RESIZE_NEAREST_NEIGHBOR":
            assert not o.alignCorners and (fe[0],fe[3])==(fs[0],fs[3])
            assert fs[1]%fe[1]==0 and fs[2]%fe[2]==0
            return f"ampliar({r},{w},{forma(fe)},{forma(fs)});"
        if n=="PAD":
            pad=self.data(ins[1])
            assert not pad[[0,3]].any()
            hw=[tuple(map(int,p)) for p in pad[1:3]]
            return f"referencia::pad({forma(fe)},{r},{hw},{forma(fs)},{w},{zs});"
        act=tuple(map(int,rango_activacion(NOMBRES_ACT[o.fusedActivationFunction],ss,zs)))
        if n=="ADD":
            assert fe==fs
            se2,ze2=self.q(ins[1])
            if self.shape(ins[1])==fs:
                r2=self.r(ins[1])
            else:
                # Difusión de un escalar constante: la aritmética por elemento de
                # BroadcastAdd4DSlow es la misma; se expande la constante en la generación.
                assert ins[1] not in self.rangos and self.data(ins[1]).size==1
                nombre=f"{self.prefijo}-{ins[1]}-difundido.bin"
                (self.destino/nombre).write_bytes(np.broadcast_to(self.data(ins[1]).reshape(-1),
                                                                  (int(np.prod(fs)),)).tobytes())
                r2=f'bytes_i8(include_bytes!("{nombre}"))'
            (m1,s1),(m2,s2),(mo,so)=parametros_add(se,se2,ss)
            p=f"Add{{off1:{-ze},off2:{-ze2},off_salida:{zs},left_shift:20,m1:{m1},s1:{s1},m2:{m2},s2:{s2},mo:{mo},so:{so},act:{act}}}"
            return f"referencia::add(&{p},{r},{r2},{w});"
        stride=(int(o.strideH),int(o.strideW))
        pool=n=="MAX_POOL_2D"
        dil=(1,1) if pool else (int(o.dilationHFactor),int(o.dilationWFactor))
        kernel=(o.filterHeight,o.filterWidth) if pool else self.shape(ins[1])[1:3]
        pad=tuple(padding_tflm("VALID" if o.padding else "SAME",dim,k,st,d)[0]
                  for dim,k,st,d in zip(fe[1:3],kernel,stride,dil))
        if pool:
            p=f"Pool{{ventana:{kernel},stride:{stride},pad:{pad},act:{act}}}"
            return f"referencia::max_pool(&{p},{forma(fe)},{r},{forma(fs)},{w});"
        fw=self.shape(ins[1])
        q=self.sg.tensors[ins[1]].quantization
        assert not np.any(q.zeroPoint)
        multip=[quantize_multiplier(se*float(v)/ss) for v in np.broadcast_to(q.scale,(fs[3],))]
        p=f"Conv{{stride:{stride},dilatacion:{dil},pad:{pad},off_entrada:{-ze},off_salida:{zs},act:{act},mult:&{[m for m,h in multip]},shift:&{[h for m,h in multip]}}}"
        bias=[] if len(ins)<3 or ins[2]<0 else self.data(ins[2]).reshape(-1).tolist()
        args=f"{forma(fe)},{r},{forma(fw)},{self.r(ins[1])},&{bias},{forma(fs)},{w}"
        if n=="DEPTHWISE_CONV_2D":
            return f"referencia::depthwise(&{p},{o.depthMultiplier},{args});"
        if fw[1:3]==[1,1] and stride==(1,1) and fw[3]==fe[3]:
            return f"if opt {{ puntual(&{p},{args}); }} else {{ referencia::conv2d(&{p},{args}); }}"
        return f"referencia::conv2d(&{p},{args});"

    def guardar(self):
        cuerpo=[]
        e=int(self.sg.inputs[0])
        offset,tam=self.rangos[e]
        cuerpo.append(f"core::ptr::copy_nonoverlapping(entrada,a.add({offset}),{tam});")
        for i,op in enumerate(self.sg.operators):
            c=self.m.operatorCodes[op.opcodeIndex]
            n=NOMBRES_OP[max(c.builtinCode,c.deprecatedBuiltinCode)]
            ins,outs=list(map(int,op.inputs)),list(map(int,op.outputs))
            rangos=[self.rangos[t] for t in dict.fromkeys(ins+outs) if t in self.rangos]
            for j,(off,size) in enumerate(rangos):
                assert all(off+size<=o or o+l<=off for o,l in rangos[j+1:])
            lineas=self.emitir(n,op,ins,outs)
            cuerpo.append(f"// {i}: {n}")
            cuerpo.extend([lineas] if isinstance(lineas,str) else lineas)
        for i,s in enumerate(self.sg.outputs):
            offset,tam=self.rangos[int(s)]
            cuerpo.append(f"core::ptr::copy_nonoverlapping(a.add({offset}),salidas[{i}],{tam});")
        (self.destino/(self.prefijo+".rs")).write_text(
            f"// Modelo SHA-256 {self.sha}\nuse super::*;\npub const ARENA:usize={self.arena};\n"
            +"pub unsafe fn ejecutar(a:*mut u8, entrada:*const u8,salidas:[*mut u8;3],opt:bool){\n"
            +"\n".join(cuerpo)+"\n}\n",encoding="utf8")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lab",type=Path,required=True)
    ap.add_argument("--salida",type=Path,required=True)
    ap.add_argument("--modelo",choices=["swift","tiny","ambos"],default="ambos")
    args=ap.parse_args()
    args.salida.mkdir(parents=True,exist_ok=True)
    for pref,ruta in zip(["swift","tiny"],MODELOS):
        if args.modelo in (pref,"ambos"):
            Grafo(args.lab/ruta,args.salida,pref).guardar()

