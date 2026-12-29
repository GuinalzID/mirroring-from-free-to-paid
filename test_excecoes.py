# GuinalzID/mirroring-from-free-to-paid · FT-024 · RCF.md
# SPDX-License-Identifier: MPL-2.0
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from workflows import mirror as m
from test_politica import validar, autorizar, SHA
from test_promocao import build

LOTE = {"site.webmanifest": b"{}".ljust(618), ".vite/manifest.json": b"{}".ljust(1770),
        "previa/index.html": b"<html></html>".ljust(5_029_179)}


class Excecoes(unittest.TestCase):
    def test_exatas(self):
        for n, b in LOTE.items():
            item = {n:b}
            self.assertRaises(ValueError, validar, item)
            for campo, valor in (("sha256","0"*64), ("bytes",len(b)+1), ("tipo","svg")):
                regra = autorizar(item)
                regra["arquivos"][n][campo] = valor
                self.assertRaises(ValueError, validar, item, regras=regra)
            self.assertRaises(ValueError, validar, item, "padrao", autorizar(item))
        self.assertEqual(validar(LOTE, regras=autorizar(LOTE)), LOTE | {".nojekyll":b"", "index.html":b"A"})

    def test_tetos(self):
        bloco = b"x"*16_000_000
        for lote in ({"a.html":bloco+b"x"}, dict.fromkeys(["a.html","b.html","c.html","d.html"],bloco)):
            self.assertRaises(ValueError, validar, lote, regras=autorizar(lote))
        self.assertEqual(validar({"a.html":bloco}, regras=autorizar({"a.html":bloco}))["a.html"], bloco)

    def test_reservados_e_links(self):
        for nome in (".vite/autre.json",".Vite/manifest.json",".vite/../index.html",".env",
                     m.CONFIG,"destino.json","mirror.json","secret.json",".git/config","x/.vite/manifest.json"):
            lote = {nome:b"x"}
            self.assertRaises(ValueError, validar, lote, regras=autorizar(lote))
        segredo = {"site.webmanifest": b"github_pat_"+b"x"*40}
        self.assertRaisesRegex(m.Recusa, "SEGREDO", validar, segredo, regras=autorizar(segredo))
        with zipfile.ZipFile(io.BytesIO(build(LOTE | {"index.html": b"A"}))) as z:
            z.getinfo("site/.vite/manifest.json").external_attr = 0o120777 << 16
            self.assertRaisesRegex(m.Recusa, "ESTRUTURA_ZIP", m.pacote, None, "pages", "volume", z,
                                   politica_publica=autorizar(LOTE))

    def test_upload_isolado_e_https(self):
        with TemporaryDirectory() as d:
            site, publico = Path(d)/"site", Path(d)/"publico"
            arquivos = validar(LOTE, regras=autorizar(LOTE)) | {m.CONFIG:b"privado"}
            itens = {k:m.objeto(v) for k,v in arquivos.items()}
            for n,b in (arquivos | {".git/config":b"x","residuo.js":b"x"}).items():
                p = site/n
                p.parent.mkdir(exist_ok=True,parents=True)
                p.write_bytes(b)
            cfg = dict(politica="volume", politica_publica=autorizar(LOTE))
            m.preparar_pages(site, publico, cfg, itens, SHA)
            self.assertEqual({p.relative_to(publico).as_posix():p.read_bytes() for p in publico.rglob("*") if p.is_file()},
                             LOTE | {"index.html":b"A","mirror-version.txt":SHA.encode()})
            self.assertRaises(ValueError, m.preparar_pages, site, Path(d)/"a", cfg, itens | {".git/config":m.objeto(b"x")}, SHA)
            (site/"index.html").write_bytes(b"B")
            self.assertRaisesRegex(m.Recusa, "INTEGRIDADE", m.preparar_pages, site, Path(d)/"b", cfg, itens, SHA)
        with patch.object(m, "build_opener") as op:
            r = op.return_value.open.return_value.__enter__.return_value
            r.status = 200
            for ultimo in (b"errado", LOTE["previa/index.html"]):
                r.read.side_effect = [SHA.encode(), b"A", *list(LOTE.values())[:2], ultimo]
                self.assertEqual(m.verificar_http("https://example.org/", SHA, b"A", LOTE), ultimo != b"errado")
        modelo = Path("workflows/publish.yml").read_text(encoding="utf-8")
        self.assertIn("path: publico\n          include-hidden-files: true", modelo)
