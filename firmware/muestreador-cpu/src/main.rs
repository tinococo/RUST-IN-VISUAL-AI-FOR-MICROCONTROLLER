//! Muestreador estadístico de CPU para Windows x64 que no requiere privilegios de administrador.
//!
//! Lanza un proceso, espera la marca `BUCLE_INICIO` en su stderr y, hasta `BUCLE_FIN`, suspende
//! su hilo de inferencia a intervalos aleatorios, recorre la pila con `StackWalk64` (usa la
//! información de desenrollado `.pdata` del PE, por lo que no necesita frame pointers) y lo
//! reanuda. No modifica ni instrumenta el código del proceso medido.
//!
//! Uso: muestreador <min_us> <max_us> <muestras.tsv> -- <ejecutable> [argumentos...]
//!
//! Salida (TSV): una línea por muestra con `t_ns`, `detenido_ns` y la pila, de la hoja a la raíz, como
//! `modulo!rva` en hexadecimal. La simbolización se hace después, fuera de línea, con
//! `llvm-symbolizer` y el `.pdb` (`scripts/vision/simbolizar_muestras.py`).
//!
//! Limitaciones (documentadas también en el informe):
//! - Solo se muestrea el hilo con más tiempo de CPU de usuario al empezar el bucle.
//! - El intervalo es de espera activa con `Instant`; su resolución real se registra.
//! - Cada muestra detiene el hilo mientras se recorre la pila: el coste se mide comparando
//!   la latencia con y sin muestreador.
use std::collections::HashMap;
use std::ffi::c_void;
use std::io::{BufRead, BufReader, Write};
use std::mem::zeroed;
use std::os::windows::io::AsRawHandle;
use std::process::{Command, Stdio};
use std::sync::Arc;
use std::sync::atomic::{AtomicU8, Ordering};
use std::time::{Duration, Instant};

use windows_sys::Win32::Foundation::{CloseHandle, FALSE, HANDLE, HMODULE, TRUE};
use windows_sys::Win32::System::Diagnostics::Debug::{
    AddrModeFlat, CONTEXT, ReadProcessMemory, CONTEXT_FULL_AMD64, GetThreadContext, STACKFRAME64,
    StackWalk64, SymCleanup, SymFunctionTableAccess64, SymGetModuleBase64, SymInitialize,
    SymRefreshModuleList, SymSetOptions, SYMOPT_DEFERRED_LOADS, SYMOPT_NO_PROMPTS,
};
use windows_sys::Win32::System::Diagnostics::ToolHelp::{
    CreateToolhelp32Snapshot, TH32CS_SNAPTHREAD, THREADENTRY32, Thread32First, Thread32Next,
};
use windows_sys::Win32::System::ProcessStatus::GetModuleBaseNameW;
use windows_sys::Win32::System::SystemInformation::IMAGE_FILE_MACHINE_AMD64;
use windows_sys::Win32::System::Threading::{
    GetProcessId, GetThreadTimes, OpenThread, ResumeThread, SuspendThread,
    THREAD_GET_CONTEXT, THREAD_QUERY_INFORMATION, THREAD_SUSPEND_RESUME,
};

/// Bytes de pila copiados en cada muestra (las pilas de Tract en V8 ocupan unos pocos KiB).
const PILA_MAX: usize = 64 * 1024;
static mut COPIA: [u8; PILA_MAX] = [0; PILA_MAX];
static mut COPIA_BASE: u64 = 0;
static mut COPIA_LEN: usize = 0;

/// Lectura de memoria para StackWalk64: la pila se sirve desde la copia tomada con el hilo
/// detenido; el resto (código, .pdata) es inmutable y se lee del proceso.
unsafe extern "system" fn leer_memoria(
    hproc: HANDLE,
    dir: u64,
    buf: *mut c_void,
    n: u32,
    leidos: *mut u32,
) -> i32 {
    unsafe {
        let (b, l) = (COPIA_BASE, COPIA_LEN as u64);
        if dir >= b && dir + n as u64 <= b + l {
            std::ptr::copy_nonoverlapping(
                (&raw const COPIA as *const u8).add((dir - b) as usize),
                buf as *mut u8,
                n as usize,
            );
            *leidos = n;
            return 1;
        }
        let mut r = 0usize;
        let ok = ReadProcessMemory(hproc, dir as *const c_void, buf, n as usize, &mut r);
        *leidos = r as u32;
        ok
    }
}

/// CONTEXT exige alineación de 16 bytes en x64.
#[repr(C, align(16))]
struct Contexto(CONTEXT);

/// Generador xorshift64*: intervalos aleatorios reproducibles para no sincronizarse con el
/// periodo de la inferencia (aliasing).
struct Azar(u64);
impl Azar {
    fn siguiente(&mut self) -> u64 {
        self.0 ^= self.0 >> 12;
        self.0 ^= self.0 << 25;
        self.0 ^= self.0 >> 27;
        self.0.wrapping_mul(0x2545F4914F6CDD1D)
    }
}

fn ft_a_u64(a: windows_sys::Win32::Foundation::FILETIME) -> u64 {
    ((a.dwHighDateTime as u64) << 32) | a.dwLowDateTime as u64
}

/// Hilo del proceso con más tiempo de CPU de usuario (el que ejecuta la inferencia).
unsafe fn hilo_principal(pid: u32) -> (u32, usize) {
    unsafe {
        let snap = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
        let mut te: THREADENTRY32 = zeroed();
        te.dwSize = size_of::<THREADENTRY32>() as u32;
        let (mut mejor, mut mejor_t, mut n) = (0u32, 0u64, 0usize);
        if Thread32First(snap, &mut te) != 0 {
            loop {
                if te.th32OwnerProcessID == pid {
                    n += 1;
                    let h = OpenThread(THREAD_QUERY_INFORMATION, FALSE, te.th32ThreadID);
                    let (mut c, mut s, mut k, mut u) = (zeroed(), zeroed(), zeroed(), zeroed());
                    if !h.is_null() && GetThreadTimes(h, &mut c, &mut s, &mut k, &mut u) != 0 {
                        let t = ft_a_u64(u);
                        if t >= mejor_t {
                            mejor = te.th32ThreadID;
                            mejor_t = t;
                        }
                    }
                    if !h.is_null() {
                        CloseHandle(h);
                    }
                }
                if Thread32Next(snap, &mut te) == 0 {
                    break;
                }
            }
        }
        CloseHandle(snap);
        (mejor, n)
    }
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let sep = a.iter().position(|x| x == "--").expect("falta --");
    assert!(sep == 4, "uso: muestreador <min_us> <max_us> <muestras.tsv> -- <exe> [args]");
    let (min_us, max_us): (u64, u64) = (a[1].parse().unwrap(), a[2].parse().unwrap());
    let mut salida = std::io::BufWriter::new(std::fs::File::create(&a[3]).unwrap());

    let mut hijo = Command::new(&a[5])
        .args(&a[6..])
        .stderr(Stdio::piped())
        .spawn()
        .expect("no se pudo lanzar el proceso");
    let hproc = hijo.as_raw_handle() as HANDLE;
    let pid = unsafe { GetProcessId(hproc) };

    // 0 = antes del bucle, 1 = dentro, 2 = terminado.
    let fase = Arc::new(AtomicU8::new(0));
    let f2 = fase.clone();
    let stderr = hijo.stderr.take().unwrap();
    let lector = std::thread::spawn(move || {
        for l in BufReader::new(stderr).lines().map_while(Result::ok) {
            if l.contains("BUCLE_INICIO") {
                f2.store(1, Ordering::SeqCst);
            } else if l.contains("BUCLE_FIN") {
                f2.store(2, Ordering::SeqCst);
            } else {
                eprintln!("[hijo] {l}");
            }
        }
        f2.store(2, Ordering::SeqCst);
    });
    while fase.load(Ordering::SeqCst) == 0 {
        std::thread::sleep(Duration::from_millis(1));
    }

    let (tid, n_hilos) = unsafe { hilo_principal(pid) };
    let hhilo = unsafe {
        OpenThread(THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, tid)
    };
    assert!(!hhilo.is_null(), "no se pudo abrir el hilo {tid}");
    // TRUE: carga los módulos ya presentes en el proceso para disponer de su .pdata.
    unsafe {
        // Carga diferida: para desenrollar solo hace falta la tabla .pdata de cada imagen;
        // los símbolos del .pdb se resuelven fuera de línea con llvm-symbolizer.
        SymSetOptions(SYMOPT_DEFERRED_LOADS | SYMOPT_NO_PROMPTS);
        assert!(SymInitialize(hproc, std::ptr::null(), TRUE) != 0, "SymInitialize falló");
        SymRefreshModuleList(hproc);
    }

    let mut modulos: HashMap<u64, String> = HashMap::new();
    let mut azar = Azar(0x9E3779B97F4A7C15);
    let t0 = Instant::now();
    let (mut n, mut fallos, mut ocupado_ns) = (0u64, 0u64, 0u128);
    writeln!(salida, "# hilo={tid} hilos_proceso={n_hilos} min_us={min_us} max_us={max_us}").unwrap();
    let mut pila: Vec<String> = Vec::with_capacity(64);
    while fase.load(Ordering::SeqCst) == 1 {
        let espera = min_us + azar.siguiente() % (max_us - min_us + 1);
        let objetivo = Instant::now() + Duration::from_micros(espera);
        while Instant::now() < objetivo {
            std::hint::spin_loop();
        }
        let inicio = Instant::now();
        let detenido: u128;
        unsafe {
            if SuspendThread(hhilo) == u32::MAX {
                break; // el hilo ya terminó
            }
            let mut ctx: Contexto = zeroed();
            ctx.0.ContextFlags = CONTEXT_FULL_AMD64;
            // GetThreadContext espera a que la suspensión sea efectiva.
            if GetThreadContext(hhilo, &mut ctx.0) == 0 {
                ResumeThread(hhilo);
                fallos += 1;
                continue;
            }
            // Con el hilo detenido solo se copia la pila desde RSP; el desenrollado se hace
            // después sobre esa copia, que es una instantánea coherente con el contexto.
            let rsp = ctx.0.Rsp;
            let mut tam = PILA_MAX;
            loop {
                let mut leidos = 0usize;
                if ReadProcessMemory(hproc, rsp as *const c_void, (&raw mut COPIA) as *mut c_void, tam, &mut leidos) != 0 {
                    COPIA_LEN = leidos;
                    break;
                }
                tam /= 2; // el bloque cruzaba la base de la pila: se reduce
                if tam < 4096 {
                    COPIA_LEN = 0;
                    break;
                }
            }
            COPIA_BASE = rsp;
            ResumeThread(hhilo);
            detenido = inicio.elapsed().as_nanos();
            ocupado_ns += detenido;
            let mut sf: STACKFRAME64 = zeroed();
            sf.AddrPC.Offset = ctx.0.Rip;
            sf.AddrPC.Mode = AddrModeFlat;
            sf.AddrStack.Offset = ctx.0.Rsp;
            sf.AddrStack.Mode = AddrModeFlat;
            sf.AddrFrame.Offset = ctx.0.Rbp;
            sf.AddrFrame.Mode = AddrModeFlat;
            let mut pcs: Vec<u64> = Vec::with_capacity(64);
            for _ in 0..64 {
                let ok = StackWalk64(
                    IMAGE_FILE_MACHINE_AMD64 as u32,
                    hproc,
                    hhilo,
                    &mut sf,
                    &mut ctx.0 as *mut CONTEXT as *mut c_void,
                    Some(leer_memoria),
                    Some(SymFunctionTableAccess64),
                    Some(SymGetModuleBase64),
                    None,
                );
                if ok == 0 || sf.AddrPC.Offset == 0 {
                    break;
                }
                pcs.push(sf.AddrPC.Offset);
            }
            // La resolución de módulos se hace con el hilo ya reanudado.
            pila.clear();
            for (i, &pc) in pcs.iter().enumerate() {
                // Las direcciones de retorno apuntan a la instrucción siguiente a la llamada:
                // se resta 1 en los marcos no hoja para atribuir la línea de la llamada.
                let pc_atr = if i == 0 { pc } else { pc - 1 };
                let base = SymGetModuleBase64(hproc, pc_atr);
                if base == 0 {
                    break; // marco fuera de cualquier módulo: el desenrollado ya no es fiable
                }
                let nombre = modulos.entry(base).or_insert_with(|| {
                    let mut buf = [0u16; 260];
                    let l = GetModuleBaseNameW(hproc, base as HMODULE, buf.as_mut_ptr(), 260);
                    String::from_utf16_lossy(&buf[..l as usize])
                });
                pila.push(format!("{}!{:x}", nombre, pc_atr - base));
            }
        }
        n += 1;
        writeln!(salida, "{}	{}	{}", t0.elapsed().as_nanos(), detenido, pila.join(";")).unwrap();
    }
    let dur = t0.elapsed();
    unsafe {
        SymCleanup(hproc);
        CloseHandle(hhilo);
    }
    let estado = hijo.wait().unwrap();
    lector.join().unwrap();
    writeln!(
        salida,
        "# muestras={n} fallos={fallos} duracion_s={:.3} ocupado_ms={:.3} estado={estado}",
        dur.as_secs_f64(),
        ocupado_ns as f64 / 1e6
    )
    .unwrap();
    eprintln!(
        "muestras={n} fallos={fallos} duracion_s={:.3} detenido_ms={:.1} hilos={n_hilos}",
        dur.as_secs_f64(),
        ocupado_ns as f64 / 1e6
    );
}
