use std::alloc::{GlobalAlloc, Layout, System};
use std::env;
use std::fs;
use std::io::{BufWriter, Write};
use std::path::Path;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::SeqCst};
use tract_onnx::prelude::*;
use tract_onnx::tract_core::internal::{bail, ensure};
use tract_onnx::tract_core::plan::eval;

struct Contador;
#[global_allocator]
static ASIGNADOR: Contador = Contador;
static VIVOS: AtomicUsize = AtomicUsize::new(0);
static PICO: AtomicUsize = AtomicUsize::new(0);
static TRAZAR: AtomicBool = AtomicBool::new(false);
static INDICE: AtomicUsize = AtomicUsize::new(0);
static NODO: AtomicUsize = AtomicUsize::new(0);
const CAPACIDAD: usize = 65536;

struct Evento {
    clase: AtomicUsize,
    ptr: AtomicUsize,
    bytes: AtomicUsize,
    nodo: AtomicUsize,
}
static EVENTOS: [Evento; CAPACIDAD] = [const {
    Evento {
        clase: AtomicUsize::new(0),
        ptr: AtomicUsize::new(0),
        bytes: AtomicUsize::new(0),
        nodo: AtomicUsize::new(0),
    }
}; CAPACIDAD];

fn evento(clase: usize, ptr: usize, bytes: usize) {
    if TRAZAR.load(SeqCst) {
        let i = INDICE.fetch_add(1, SeqCst);
        if let Some(e) = EVENTOS.get(i) {
            e.clase.store(clase, SeqCst);
            e.ptr.store(ptr, SeqCst);
            e.bytes.store(bytes, SeqCst);
            e.nodo.store(NODO.load(SeqCst), SeqCst);
        }
    }
}
fn alta(ptr: *mut u8, n: usize) {
    if !ptr.is_null() {
        let actual = VIVOS.fetch_add(n, SeqCst) + n;
        PICO.fetch_max(actual, SeqCst);
        evento(1, ptr as usize, n);
    }
}
fn baja(ptr: *mut u8, n: usize) {
    VIVOS.fetch_sub(n, SeqCst);
    evento(2, ptr as usize, n);
}
unsafe impl GlobalAlloc for Contador {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let p = unsafe { System.alloc(l) };
        alta(p, l.size());
        p
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        let p = unsafe { System.alloc_zeroed(l) };
        alta(p, l.size());
        p
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        baja(p, l.size());
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        let nuevo = unsafe { System.realloc(p, l, n) };
        if !nuevo.is_null() {
            baja(p, l.size());
            alta(nuevo, n);
        }
        nuevo
    }
}

#[repr(C)]
#[derive(Default)]
struct ContadoresWindows {
    cb: u32,
    fallos: u32,
    pico_residente: usize,
    residente: usize,
    pool_paginado_max: usize,
    pool_paginado: usize,
    pool_fijo_max: usize,
    pool_fijo: usize,
    paginacion: usize,
    pico_paginacion: usize,
    privado: usize,
}
#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetCurrentProcess() -> *mut std::ffi::c_void;
    fn K32GetProcessMemoryInfo(
        proceso: *mut std::ffi::c_void,
        datos: *mut ContadoresWindows,
        bytes: u32,
    ) -> i32;
}
fn windows() -> ContadoresWindows {
    let mut w = ContadoresWindows::default();
    w.cb = std::mem::size_of_val(&w) as u32;
    assert_ne!(
        unsafe { K32GetProcessMemoryInfo(GetCurrentProcess(), &mut w, w.cb) },
        0
    );
    w
}
struct Fase {
    nombre: &'static str,
    inicio: usize,
    pico: usize,
    fin: usize,
    win: ContadoresWindows,
}
fn medir<T>(
    nombre: &'static str,
    fases: &mut Vec<Fase>,
    f: impl FnOnce() -> TractResult<T>,
) -> TractResult<T> {
    let inicio = VIVOS.load(SeqCst);
    PICO.store(inicio, SeqCst);
    let resultado = f()?;
    fases.push(Fase {
        nombre,
        inicio,
        pico: PICO.load(SeqCst),
        fin: VIVOS.load(SeqCst),
        win: windows(),
    });
    Ok(resultado)
}
fn flotantes(ruta: &Path) -> TractResult<Vec<f32>> {
    let b = fs::read(ruta)?;
    ensure!(b.len() % 4 == 0);
    Ok(b.chunks_exact(4)
        .map(|v| f32::from_le_bytes(v.try_into().unwrap()))
        .collect())
}
fn main() -> TractResult<()> {
    let args: Vec<_> = env::args().collect();
    ensure!(
        args.len() == 4,
        "Uso: memoria_runtime directorio_modelo salida fases|traza"
    );
    let base = Path::new(&args[1]);
    let destino = Path::new(&args[2]);
    let traza = match args[3].as_str() {
        "traza" => true,
        "fases" => false,
        _ => bail!("Modo desconocido"),
    };
    let modelo = base.join("models/tinyissimo-v8.onnx");
    let mut fases = Vec::with_capacity(8);
    let tensor = medir("entrada", &mut fases, || {
        Ok(Tensor::from_shape(
            &[1, 3, 128, 128],
            &flotantes(&base.join("fixtures/input.f32"))?,
        )?
        .into_tvalue())
    })?;
    let inferido = medir("importacion", &mut fases, || {
        tract_onnx::onnx().model_for_path(&modelo)
    })?;
    let grafo = medir("optimizacion", &mut fases, || inferido.into_optimized())?;
    let plan = medir("planificacion", &mut fases, || grafo.into_runnable())?;
    let mut estado = medir("estado", &mut fases, || SimpleState::new(&plan))?;
    let entrada = tvec![tensor];
    TRAZAR.store(traza, SeqCst);
    let salida = medir("inferencia", &mut fases, || {
        if !traza {
            return estado.run(entrada);
        }
        estado.run_plan_with_eval(entrada, |sesion, estado, nodo, datos| {
            NODO.store(nodo.id + 1, SeqCst);
            let salidas = eval(sesion, estado, nodo, datos)?;
            for valor in &salidas {
                if valor.datum_type() == DatumType::F32 {
                    evento(3, valor.as_ptr::<f32>()? as usize, valor.len() * 4);
                }
            }
            NODO.store(0, SeqCst);
            Ok::<_, TractError>(salidas)
        })
    })?;
    // Tras la inferencia se destruye solamente la caché MMM para identificar sus reservas.
    NODO.store(usize::MAX, SeqCst);
    medir("liberar_scratch_mmm", &mut fases, || {
        drop(
            estado
                .session_state
                .cached_mmm_scratch_space
                .borrow_mut()
                .take(),
        );
        Ok(())
    })?;
    TRAZAR.store(false, SeqCst);
    let referencia = flotantes(&base.join("fixtures/reference_onnx.f32"))?;
    let actual = salida[0].as_slice::<f32>()?;
    ensure!(actual.len() == 8064 && actual.len() == referencia.len());
    ensure!(
        actual
            .iter()
            .zip(&referencia)
            .all(|(a, b)| (a - b).abs() <= 1e-4 + 1e-3 * b.abs())
    );
    fs::create_dir_all(destino)?;
    let mut csv = BufWriter::new(fs::File::create(
        destino.join(format!("fases-{}.csv", args[3])),
    )?);
    writeln!(
        csv,
        "fase,heap_inicio_B,heap_pico_B,heap_fin_B,residente_fin_B,pico_residente_acumulado_B,privado_fin_B"
    )?;
    for f in fases {
        writeln!(
            csv,
            "{},{},{},{},{},{},{}",
            f.nombre, f.inicio, f.pico, f.fin, f.win.residente, f.win.pico_residente, f.win.privado
        )?;
    }
    csv.flush()?;
    if traza {
        let n = INDICE.load(SeqCst);
        ensure!(n <= CAPACIDAD, "Traza incompleta: {n}");
        let mut csv = BufWriter::new(fs::File::create(destino.join("eventos.csv"))?);
        writeln!(csv, "tipo,direccion,bytes,nodo")?;
        for e in &EVENTOS[..n] {
            let id = e.nodo.load(SeqCst);
            let nombre = match id {
                0 => "plan",
                usize::MAX => "liberar_scratch_mmm",
                _ => &plan.model().node(id - 1).name,
            };
            writeln!(
                csv,
                "{},{},{},{}",
                e.clase.load(SeqCst),
                e.ptr.load(SeqCst),
                e.bytes.load(SeqCst),
                nombre
            )?;
        }
        csv.flush()?;
    }
    println!("Validación host completada con {} valores.", actual.len());
    Ok(())
}
