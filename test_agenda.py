# GuinalzID/mirroring-from-free-to-paid · FT-042 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import adesao
import atualizar as a
import instalar as i
from montar import montar
from test_ciclo import CONFIG


class Agenda(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = Path(t.name).resolve()
        self.p = self.base/"politica.json"
        hooks = {"testar":["/usr/bin/python3","-I","-B","@hooks/prova.py"]}
        self.p.write_bytes(a.serializar(dict(CONFIG,fonte=a.OFICIAL,hooks=hooks)))
        (self.base/"prova.py").write_bytes(b"pass\n")
        self.novo = self.base/(i.PRODUTO+"-0.0.13")
        with ZipFile(BytesIO(montar("0.0.13"))) as z:
            z.extractall(self.base)
        self.iniciar("clone")

    def iniciar(self,nome):
        self.par = self.base/nome
        (self.par/".git").mkdir(parents=True)
        (self.par/".github/workflows").mkdir(parents=True)
        (self.par/".github/workflows/entrega.yml").write_bytes(b"on: push\n")
        self.fluxo = self.par/adesao.FLUXO

    def inventario(self):
        return {p.relative_to(self.par).as_posix():p.read_bytes()
                for p in self.par.rglob("*") if p.is_file() and ".git" not in p.parts}

    def cli(self,pacote,*extras):
        cmd = [sys.executable,"-I","-B",str(pacote/"instalar.py"),str(self.par),
               "--supervisor","--politica",str(self.p),"--hooks",str(self.base),*extras]
        return subprocess.check_output(cmd)

    def instalar(self,agenda=None,anterior=None):
        return i.instalar(self.par,supervisor=True,politica=self.p,hooks=self.base,
                          supervisor_anterior=anterior,agenda=agenda,aplicar=True)

    def test_padrao_e_acoes(self):
        self.cli(self.novo,"--aplicar")
        fluxo = self.fluxo.read_text(encoding="utf-8")
        self.assertEqual(fluxo.count("  workflow_dispatch:"),1)
        for proibido in ("schedule:", "cron:", "@AGENDA@", "@MINUTO@"):
            self.assertNotIn(proibido,fluxo)
        for exigido in ("options: [diagnostico, iniciar, reconciliar, retomar]",
                        "github.event.repository.private","github.event.repository.default_branch",
                        "vars.MIRROR_ATUALIZAR == 'true'", "diagnostico) args=(--estado-github)",
                        "iniciar) export MIRROR_INICIAR=true", "reconciliar) args=(--estado-github --aplicar)",
                        "retomar) args=(--estado-github --aplicar --retomar)", "mirror-atualizacao"):
            self.assertIn(exigido,fluxo)
        self.assertEqual(self.instalar(),[])
        self.assertEqual(self.instalar("manual"),[])

    def test_escolha_e_retorno(self):
        self.instalar()
        antes = self.inventario()
        self.assertEqual(self.instalar("horaria"),[adesao.FLUXO])
        horario = self.fluxo.read_bytes()
        self.assertEqual(horario.count(b"  schedule:"),1)
        self.assertIn(f"cron: '{int(a.digest(b'1-2')[:8],16)%60} * * * *'".encode(),horario)
        self.assertEqual(self.instalar(),[])
        self.assertEqual(self.instalar("horaria"),[])
        self.assertEqual(self.fluxo.read_bytes(),horario)
        self.assertEqual(self.instalar("manual"),[adesao.FLUXO])
        self.assertEqual(self.inventario(),antes)
        self.assertEqual(self.instalar(),[])

    def test_migracao_legada(self):
        for v in ("0.0.9","0.0.10","0.0.11","0.0.12"):
            with self.subTest(v=v), ZipFile(next(Path("dist/releases/v"+v).glob("*.zip"))) as z:
                z.extractall(self.base)
                anterior = self.base/(i.PRODUTO+"-"+v)
                self.iniciar("par-"+v)
                self.cli(anterior,"--aplicar")
                antes = self.inventario()
                self.assertIn(b"  schedule:",antes[adesao.FLUXO])
                if v=="0.0.12":
                    self.cli(self.novo,"--supervisor-anterior",str(anterior))
                    self.assertEqual(self.inventario(),antes)
                    self.cli(self.novo,"--supervisor-anterior",str(anterior),"--aplicar")
                else:
                    self.instalar(anterior=anterior)
                depois = self.inventario()
                self.assertNotIn(b"schedule:",depois[adesao.FLUXO])
                self.assertEqual(set(antes),set(depois))
                for n in (adesao.PASTA+"politica.json",adesao.PASTA+"hooks/prova.py",
                          ".github/workflows/entrega.yml"):
                    self.assertEqual(antes[n],depois[n])
                self.assertEqual(self.instalar(anterior=anterior),[])
                self.assertEqual(self.inventario(),depois)

    def test_atualizacao_preserva_escolha_explicita(self):
        # Uma cópia de teste simula outra versão com hashes diferentes.
        with (self.novo/"consulta.py").open("ab") as f:
            f.write(b"\n# teste\n")
        for modo in ("horaria","manual"):
            self.iniciar(modo)
            self.cli(self.novo,"--agenda",modo,"--aplicar")
            self.assertEqual(set(self.instalar(anterior=self.novo)),
                             {adesao.FLUXO,adesao.PASTA+"consulta.py"})
            self.assertEqual(b"schedule:" in self.fluxo.read_bytes(),modo=="horaria")
            self.assertEqual(self.instalar(anterior=self.novo),[])

    def test_recusas(self):
        with self.assertRaises(ValueError):
            i.instalar(self.par,agenda="manual",aplicar=True)
        self.assertRaises(ValueError,self.instalar,"* * * * *")
        self.instalar("horaria")
        self.fluxo.write_bytes(self.fluxo.read_bytes().replace(b" * * * *",b" 1 * * *"))
        antes = self.inventario()
        with self.assertRaisesRegex(ValueError,"divergente"):
            self.instalar("manual",self.novo)
        self.assertEqual(self.inventario(),antes)
