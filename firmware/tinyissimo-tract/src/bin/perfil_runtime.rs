use tract_onnx::tract_core::internal::ensure;
use std::{
    env, fs,
    io::{BufWriter, Write},
    path::Path,
    time::Instant,
};
use tract_onnx::{prelude::*, tract_core::plan::eval};

fn citar(s: &str) -> String {
    format!("\"{}\"", s.replace('"', "\"\""))
}

fn cargar(ruta: &Path) -> TractResult<Vec<f32>> {
    let datos = fs::read(ruta)?;
    ensure!(datos.len() % 4 == 0);
    Ok(datos
        .chunks_exact(4)
        .map(|b| f32::from_le_bytes(b.try_into().unwrap()))
        .collect())
}

fn archivo(dir: &Path, nombre: &str, cabecera: &str) -> TractResult<BufWriter<fs::File>> {
    let mut f = BufWriter::new(fs::File::create(dir.join(nombre))?);
    writeln!(f, "{cabecera}")?;
    Ok(f)
}

fn direcciones(valores: &[TValue]) -> TractResult<String> {
    let mut campos = Vec::new();
    for valor in valores {
        if valor.datum_type() == f32::datum_type() {
            campos.push(format!("{:p}:{}", valor.as_ptr::<f32>()?, valor.len() * 4));
        } else {
            campos.push(format!("{:?}:{}", valor.datum_type(), valor.len()));
        }
    }
    Ok(campos.join("|"))
}

fn validar(salida: &[TValue], referencia: &[f32]) -> TractResult<f32> {
    ensure!(salida.len() == 1 && salida[0].shape() == [1, 24, 336]);
    let datos = salida[0].as_slice::<f32>()?;
    ensure!(datos.len() == referencia.len());
    let mut maximo = 0_f32;
    for (&a, &b) in datos.iter().zip(referencia) {
        let error = (a - b).abs();
        ensure!(a.is_finite() && b.is_finite() && error <= 1e-4 + 1e-3 * b.abs());
        maximo = maximo.max(error);
    }
    Ok(maximo)
}

fn main() -> TractResult<()> {
    let args: Vec<_> = env::args().collect();
    ensure!(
        args.len() == 3,
        "Uso: perfil_runtime directorio_del_modelo directorio_de_resultados"
    );
    let origen = Path::new(&args[1]);
    let dir = Path::new(&args[2]);
    fs::create_dir_all(dir)?;
    let referencia = cargar(&origen.join("fixtures/reference_onnx.f32"))?;
    let entrada: TValue = Tensor::from_shape(
        &[1, 3, 128, 128],
        &cargar(&origen.join("fixtures/input.f32"))?,
    )?
    .into();
    let plan = tract_onnx::onnx()
        .model_for_path(origen.join("models/tinyissimo-v8.onnx"))?
        .into_optimized()?
        .into_runnable()?;
    let modelo = plan.model();
    let mut grafo = archivo(
        dir,
        "grafo.csv",
        "id,nombre,operador,entradas_id_slot,salidas_tipo_forma,etiquetas,implementacion",
    )?;
    for n in modelo.nodes() {
        let entradas = n
            .inputs
            .iter()
            .map(|i| format!("{}.{}", i.node, i.slot))
            .collect::<Vec<_>>()
            .join("|");
        let salidas = n
            .outputs
            .iter()
            .map(|o| format!("{:?}:{:?}", o.fact.datum_type, o.fact.shape))
            .collect::<Vec<_>>()
            .join("|");
        let etiquetas = (0..n.outputs.len())
            .map(|i| modelo.outlet_label(OutletId::new(n.id, i)).unwrap_or(""))
            .collect::<Vec<_>>()
            .join("|");
        let info = if n.op().name() == "Const" {
            String::new()
        } else {
            n.op().info()?.join(" / ")
        };
        writeln!(
            grafo,
            "{},{},{},{},{},{},{}",
            n.id,
            citar(&n.name),
            citar(&n.op().name()),
            citar(&entradas),
            citar(&salidas),
            citar(&etiquetas),
            citar(&info)
        )?;
    }
    grafo.flush()?;
    // La traza de punteros es una pasada separada. Se guardan direcciones sin clonar tensores.
    let mut traza = archivo(
        dir,
        "buffers.csv",
        "paso,id,nombre,entradas_direccion_bytes,salidas_direccion_bytes",
    )?;
    let mut paso = 0;
    let mut estado = SimpleState::new(&plan)?;
    let salidas = estado.run_plan_with_eval(
        tvec![entrada.clone()],
        |s, st, n, valores| -> TractResult<_> {
            let antes = direcciones(&valores)?;
            let resultado = eval(s, st, n, valores)?;
            writeln!(
                traza,
                "{},{},{},{},{}",
                paso,
                n.id,
                citar(&n.name),
                citar(&antes),
                citar(&direcciones(&resultado)?)
            )?;
            paso += 1;
            Ok(resultado)
        },
    )?;
    let maximo = validar(&salidas, &referencia)?;
    drop(estado);
    traza.flush()?;
    const REPETICIONES: usize = 30;
    for _ in 0..5 {
        validar(&plan.run(tvec![entrada.clone()])?, &referencia)?;
    }
    let mut muestras = Vec::with_capacity(REPETICIONES * paso);
    for rep in 0..REPETICIONES {
        let mut estado = SimpleState::new(&plan)?;
        let salida = estado.run_plan_with_eval(
            tvec![entrada.clone()],
            |s, st, n, valores| -> TractResult<_> {
                let t = Instant::now();
                let resultado = eval(s, st, n, valores)?;
                let ns = t.elapsed().as_nanos();
                muestras.push((rep, n.id, ns));
                Ok(resultado)
            },
        )?;
        validar(&salida, &referencia)?;
    }
    ensure!(muestras.len() == paso * REPETICIONES);
    let mut perfil = archivo(dir, "tiempos.csv", "repeticion,id,ns")?;
    for (r, id, ns) in muestras {
        writeln!(perfil, "{r},{id},{ns}")?;
    }
    perfil.flush()?;
    println!(
        "Nodos optimizados: {}; nodos ejecutados por pasada: {paso}; repeticiones: {REPETICIONES}; error absoluto máximo: {maximo:e}",
        modelo.nodes().len()
    );
    Ok(())
}

