# GuinalzID/mirroring-from-free-to-paid · FT-010 · RCF.md
# SPDX-License-Identifier: MPL-2.0
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from instalar import BASE, PRODUTO, instalar
from montar import montar
from workflows import mirror


class Instalacao(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.raiz = Path(temp.name).resolve()
        (self.raiz / ".git").mkdir()
        self.fluxos = self.raiz / ".github/workflows"

    def test_zip_idempotente(self):
        dados = montar("0.0.3")
        self.assertEqual(dados, montar("0.0.3"))
        pasta = PRODUTO + "-0.0.3"
        with ZipFile(BytesIO(dados)) as z:
            self.assertEqual(len(z.namelist()), 12)
            self.assertTrue(all(n.startswith(pasta + "/") for n in z.namelist()))
            z.extractall(self.raiz)
        cmd = [sys.executable, "-I", "-B", str(self.raiz/pasta/"instalar.py"),
               str(self.raiz), "--envio", "--pages"]
        subprocess.run(cmd, check=True, capture_output=True)
        self.assertFalse(self.fluxos.exists())
        subprocess.run(cmd + ["--aplicar"], check=True, capture_output=True)
        self.assertEqual(len(list(self.fluxos.iterdir())), 3)
        self.assertTrue((self.raiz/BASE/"mirror.py").is_file())
        self.assertFalse((self.raiz/BASE/"destino.json").exists())
        self.assertIn(b"0 arquivo", subprocess.check_output(cmd + ["--aplicar"]))
        for nome in ("push.yml", "mirror-reusable.yml", "publish.yml"):
            self.assertTrue((self.fluxos/(PRODUTO+"-"+nome)).exists())

    def test_transicao_preserva_motor_anterior(self):
        motor = self.raiz/BASE/"mirror.py"
        motor.parent.mkdir(parents=True)
        motor.write_bytes(b"motor anterior")
        self.assertEqual(len(instalar(self.raiz, transicao=True, aplicar=True)), 2)
        self.assertEqual(instalar(self.raiz, transicao=True, aplicar=True), [])
        self.assertEqual(motor.read_bytes(), b"motor anterior")
        self.assertEqual(len(list(self.fluxos.iterdir())), 1)

    def test_mesclar_sem_substituir(self):
        self.fluxos.mkdir(parents=True)
        alheios = [self.fluxos/"push.yml", self.fluxos/"publish.yml", self.raiz/"mirror.json",
                   self.raiz/".github/CODEOWNERS", self.raiz/".github/guinalzid/mirror.py"]
        for p in alheios:
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(b"consumidor")
        self.assertEqual(len(instalar(self.raiz, envio=True, aplicar=True)), 3)
        self.assertEqual(len(instalar(self.raiz, pages=True, aplicar=True)), 1)
        self.assertTrue(all(p.read_bytes() == b"consumidor" for p in alheios))

    def test_colisao_antes_de_qualquer_escrita(self):
        self.fluxos.mkdir(parents=True)
        colisao = self.fluxos/(PRODUTO+"-publish.yml")
        colisao.write_bytes(b"custom")
        self.assertRaises(ValueError, instalar, self.raiz, envio=True, pages=True, aplicar=True)
        self.assertEqual(list(self.fluxos.iterdir()), [colisao])
        self.assertEqual(colisao.read_bytes(), b"custom")
        self.assertFalse((self.raiz/BASE).exists())

    def test_outra_grafia_e_repositorio_aninhado(self):
        (self.raiz/".GitHub").mkdir()
        self.assertRaises(ValueError, instalar, self.raiz, aplicar=True)
        sub = self.raiz/"outro"
        (sub/".git").mkdir(parents=True)
        (sub/".github/.git").mkdir(parents=True)
        self.assertRaises(ValueError, instalar, sub, aplicar=True)

    @unittest.skipIf(sys.platform == "win32", "Links de usuário requerem permissão no Windows")
    def test_link(self):
        (self.raiz/".github").symlink_to(self.raiz/".git", target_is_directory=True)
        self.assertRaises(ValueError, instalar, self.raiz, aplicar=True)

    def test_entrada_isolada(self):
        from contextlib import chdir
        with chdir(self.raiz):
            Path("mirror.json").write_text("ignorar")
            entrada = Path(BASE)/"entrada"
            (entrada/"site").mkdir(parents=True)
            (entrada/"site/index.html").write_bytes(b"aprovado")
            (entrada/"mirror.json").write_text(json.dumps({"index.html": hashlib.sha256(b"aprovado").hexdigest()}))
            self.assertEqual(mirror.entrada_build(self.fail, {}, {})["index.html"], b"aprovado")
            self.assertEqual(mirror.CONFIG, BASE + "/destino.json")
