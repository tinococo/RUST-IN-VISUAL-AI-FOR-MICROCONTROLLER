//! Operadores de la cabeza de detección Swift-YOLO sobre tensores INT8.
use neuroyams_kernels::aritmetica::mbqm;

pub fn copiar_columnas(src: &[i8], dst: &mut [i8], paso_src: usize, paso_dst: usize,
                        inicio_src: usize, inicio_dst: usize, columnas: usize) {
    for (a, b) in src.chunks_exact(paso_src).zip(dst.chunks_exact_mut(paso_dst)) {
        b[inicio_dst..inicio_dst+columnas].copy_from_slice(&a[inicio_src..inicio_src+columnas]);
    }
}

pub fn transponer(src: &[i8], dst: &mut [i8], forma: [usize; 4], pasos: [usize; 4]) {
    let mut k = 0;
    for a in 0..forma[0] {
        for b in 0..forma[1] {
            for c in 0..forma[2] {
                for d in 0..forma[3] {
                    dst[k] = src[a*pasos[0]+b*pasos[1]+c*pasos[2]+d*pasos[3]];
                    k += 1;
                }
            }
        }
    }
}

pub fn multiplicar(a: &[i8], b: &[i8], dst: &mut [i8], ceros: [i32;3], mult: i32, shift: i32) {
    for (k, (x, y)) in a.iter().zip(dst.iter_mut()).enumerate() {
        let v = b[if b.len()==1 {0} else {k}];
        let producto = (i32::from(*x)-ceros[0]) * (i32::from(v)-ceros[1]);
        *y = (mbqm(producto,mult,shift)+ceros[2]).clamp(-128,127) as i8;
    }
}

pub fn pad(src: &[i8], dst: &mut [i8], ancho_src: usize, ancho_dst: usize, canales: usize,
           superior: usize, izquierdo: usize, valor: i8) {
    dst.fill(valor);
    for (fila, datos) in src.chunks_exact(ancho_src*canales).enumerate() {
        let inicio = ((fila+superior)*ancho_dst+izquierdo)*canales;
        dst[inicio..inicio+datos.len()].copy_from_slice(datos);
    }
}

pub fn logistica(src: &[i8], dst: &mut [i8], tabla: &[i8;256]) {
    for (x,y) in src.iter().zip(dst.iter_mut()) {
        *y = tabla[(i32::from(*x)+128) as usize];
    }
}
