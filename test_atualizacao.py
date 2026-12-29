# GuinalzID/mirroring-from-free-to-paid · FT-026 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from contextlib import redirect_stdout
import hashlib
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import instalar as i


def anterior(n, arquivo):
    pacote, = Path(f"dist/releases/v0.0.{n}").glob("*.zip")
    with ZipFile(pacote) as z:
        return z.read(pacote.stem+"/workflows/"+arquivo)


class Atualizacao(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.raiz = Path(t.name).resolve()
        (self.raiz/".git").mkdir()
        self.motor = self.raiz/i.BASE/"mirror.py"
        self.motor.parent.mkdir(parents=True)
        self.motor.write_bytes(anterior(3, "mirror.py"))
        self.assertEqual(hashlib.sha256(self.motor.read_bytes()).hexdigest(),
                         "d4470b48748d2e1e3356b428b811e1cd8cf23f46acf228e64d6c0874bc24974a")
        self.fluxos = self.raiz/".github/workflows"
        self.fluxos.mkdir()
        self.envio = self.fluxos/(i.PRODUTO+"-mirror-reusable.yml")
        self.push = self.fluxos/(i.PRODUTO+"-push.yml")

    def test_catalogo(self):
        for n in range(3,8):
            pacote, = Path(f"dist/releases/v0.0.{n}").glob("*.zip")
            with ZipFile(pacote) as z:
                for item in z.namelist():
                    if "/workflows/" in item:
                        self.assertIn(hashlib.sha256(z.read(item)).hexdigest(), i.ANTERIORES[Path(item).name])

    def test_origem_zip_e_preservacao(self):
        for p in (self.motor.parent/"destino.json", self.fluxos/"build.yml", self.fluxos/"hook.yml"):
            p.write_bytes(b"local")
        self.assertRaises(ValueError, i.instalar, self.raiz, aplicar=True)
        with redirect_stdout(io.StringIO()) as simulacao:
            self.assertEqual(len(i.instalar(self.raiz, atualizar=True, envio=True, relatar=True)), 2)
        self.assertIn("oficial anterior", simulacao.getvalue())
        self.assertIn("novo", simulacao.getvalue())
        self.assertFalse(self.envio.exists())
        i.instalar(self.raiz, atualizar=True, envio=True, aplicar=True)
        self.assertFalse(self.push.exists())
        self.assertEqual(self.motor.read_bytes(), Path("workflows/mirror.py").read_bytes())
        with redirect_stdout(io.StringIO()) as sim:
            self.assertEqual(i.instalar(self.raiz, atualizar=True, reutilizavel=True, aplicar=True, relatar=True), [])
        self.assertIn("idêntico", sim.getvalue())
        self.assertEqual(len([p for p in self.raiz.rglob("*") if p.is_file() and p.read_bytes()==b"local"]),3)

    def test_recusa_antes_da_troca(self):
        self.envio.write_bytes(anterior(7,"mirror.py"))
        with redirect_stdout(io.StringIO()) as sim:
            self.assertRaises(ValueError, i.instalar, self.raiz, atualizar=True, envio=True, aplicar=True, relatar=True)
        self.assertIn("divergente", sim.getvalue())
        self.assertFalse(list((self.raiz/".git").iterdir()))
        os.link(self.envio, self.push)
        self.assertRaises(ValueError, i.instalar, self.raiz, atualizar=True, reutilizavel=True, aplicar=True)
        self.assertEqual(self.motor.read_bytes(), anterior(3,"mirror.py"))

    def test_falha_parcial(self):
        self.envio.write_bytes(anterior(7, "mirror-reusable.yml"))
        with patch.object(i.os, "fsync", side_effect=[None, OSError("disco"), None, None]):
            self.assertRaises(OSError, i.instalar, self.raiz, atualizar=True, reutilizavel=True, aplicar=True)
        self.assertEqual(self.motor.read_bytes(), anterior(3,"mirror.py"))
        self.assertEqual(self.envio.read_bytes(), anterior(7,"mirror-reusable.yml"))
        self.assertEqual(len(i.instalar(self.raiz, atualizar=True, reutilizavel=True, aplicar=True)), 2)
        self.assertEqual(i.instalar(self.raiz, atualizar=True, reutilizavel=True), [])
