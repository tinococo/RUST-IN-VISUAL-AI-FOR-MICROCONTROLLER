import hashlib

import cv2
import numpy as np
import pytest

from neuroyams_lab.fuentes import (FuenteCarpeta, FuenteDataset, FuenteImagen, FuenteOV2640,
                                   FuenteTensor, FuenteVideo, abrir_fuente)


def _png(ruta, valor, forma=(12, 16, 3)):
    img = np.full(forma, valor, np.uint8)
    img[0, 0] = (255, 0, 0)  # píxel R en RGB
    bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    ok, buf = cv2.imencode(".png", bgr)
    assert ok
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(buf.tobytes())
    return img


def test_imagen_rgb_y_sha256(tmp_path):
    esperado = _png(tmp_path / "a.png", 100)
    f = FuenteImagen(tmp_path / "a.png")
    m = f.leer()
    assert m.imagen.dtype == np.uint8 and m.imagen.shape == (12, 16, 3)
    assert np.array_equal(m.imagen, esperado)           # RGB, no BGR
    assert m.meta["sha256"] == hashlib.sha256((tmp_path / "a.png").read_bytes()).hexdigest()
    assert len(f) == 1


def test_carpeta_y_dataset(tmp_path):
    for clase, v in (("gato", 10), ("perro", 200)):
        for k in range(2):
            _png(tmp_path / "ds" / clase / f"{k}.png", v + k)
    fc = FuenteCarpeta(tmp_path / "ds" / "gato")
    assert len(fc) == 2 and fc.leer(1).meta["indice"] == 1
    fd = FuenteDataset(tmp_path / "ds")
    assert len(fd) == 4 and fd.clases == ["gato", "perro"]
    assert fd.leer(3).etiqueta == "perro"
    assert isinstance(abrir_fuente(tmp_path / "ds"), FuenteDataset)
    assert isinstance(abrir_fuente(tmp_path / "ds" / "gato"), FuenteCarpeta)


def test_dataset_csv(tmp_path):
    _png(tmp_path / "x.png", 1)
    _png(tmp_path / "y.png", 2)
    (tmp_path / "e.csv").write_text("ruta,etiqueta\nx.png,0\ny.png,1\n", encoding="utf-8")
    f = FuenteDataset(tmp_path / "e.csv")
    assert len(f) == 2 and f.leer(1).etiqueta == 1


def test_video(tmp_path):
    ruta = tmp_path / "v.avi"
    w = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*"MJPG"), 5, (32, 24))
    if not w.isOpened():
        pytest.skip("OpenCV no puede escribir MJPG en este equipo")
    for k in range(4):
        w.write(np.full((24, 32, 3), 60 * k, np.uint8))
    w.release()
    f = FuenteVideo(ruta)
    assert len(f) == 4
    m = f.leer(2)
    assert m.imagen.shape == (24, 32, 3) and m.meta["fotograma"] == 2
    assert m.meta["sha256"] == hashlib.sha256(ruta.read_bytes()).hexdigest()
    f.cerrar()


def test_tensor_npy_y_npz(tmp_path):
    np.save(tmp_path / "t.npy", np.arange(6, dtype=np.float32).reshape(2, 3))
    f = FuenteTensor(tmp_path / "t.npy")
    m = f.leer()
    assert m.imagen is None and m.tensor.shape == (2, 3)
    np.savez(tmp_path / "t.npz", a=np.zeros((4, 4, 3), np.uint8), b=np.ones((2,), np.int8))
    g = FuenteTensor(tmp_path / "t.npz")
    assert len(g) == 2 and g.leer(0).imagen.shape == (4, 4, 3) and g.leer(1).imagen is None


def test_ov2640_no_disponible():
    f = FuenteOV2640()
    assert f.disponible is False
    with pytest.raises(NotImplementedError, match="OV2640 no adquirida"):
        f.leer()


def test_formato_no_admitido(tmp_path):
    (tmp_path / "a.gif").write_bytes(b"x")
    with pytest.raises(ValueError):
        FuenteImagen(tmp_path / "a.gif")
