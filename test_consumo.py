# GuinalzID/mirroring-from-free-to-paid · FT-049 · RCF.md
# SPDX-License-Identifier: MPL-2.0
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import instalar as i


class Consumo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name).resolve()
        (self.raiz/".git").mkdir()
        self.arq = self.raiz/i.BASE/"destino.json"
        self.arq.parent.mkdir(parents=True)
        self.cfg = dict(origem="A/P", origem_id=1, destino="B/A_P", destino_id=2)
        self.env = dict(os.environ, GITHUB_ACTIONS="false")
        self.env.pop("GH_TOKEN", None)

    def executar(self, *args):
        return subprocess.run([sys.executable,"-I","-B",i.__file__,str(self.raiz),*args],
                              env=self.env, capture_output=True)

    def arvore(self):
        return {p.relative_to(self.raiz): p.read_bytes() if p.is_file() else None
                for p in self.raiz.rglob("*")}

    def test_antes_de_qualquer_efeito(self):
        self.arq.write_text(json.dumps(dict(self.cfg, perfil="projeto", publicar=True, aguardar=False)))
        (self.raiz/"mirror.py").write_text("raise SystemExit(99)")
        antes = self.arvore()
        for modo in ("--pages","--envio","--transicao","--supervisor","--atualizar"):
            r = self.executar("--consumo","zero","--aplicar",modo)
            self.assertEqual(r.returncode, 2, r.stderr)
            obj = json.loads(r.stdout)
            self.assertFalse(obj["consumo_zero_comprovado"])
            self.assertIn("destino/build",obj["bloqueios"])
            self.assertNotIn("origem/espera",obj["bloqueios"])
            self.assertEqual({(e["conta"],e["classe"]) for e in obj["etapas"] if e["etapa"]=="hooks"},
                             {("A","incerta"),("B","incerta")})
        self.assertEqual(self.arvore(), antes)

    def test_perfis_e_falha_fechada(self):
        with patch.dict(os.environ, GITHUB_ACTIONS="false"), patch("subprocess.run",side_effect=AssertionError), \
             patch("socket.socket.connect",side_effect=AssertionError):
            self.assertIn("origem/configuracao",i.diagnosticar_consumo(self.raiz)["bloqueios"])
            for perfil, publica in (("artefatos",False),("pages",True),("projeto",False)):
                self.arq.write_text(json.dumps(dict(self.cfg,perfil=perfil)))
                r = i.diagnosticar_consumo(self.raiz)
                self.assertEqual(publica,r["publicar"])
                self.assertEqual(publica,"origem/espera" in r["bloqueios"])
                self.assertIn("origem/entrada_zip",r["bloqueios"])
                self.assertEqual(publica,any(e["classe"]=="isenta" for e in r["etapas"]))
            self.arq.write_text('{"perfil": "x"}')
            with self.assertRaises(ValueError):
                i.diagnosticar_consumo(self.raiz)
        with patch.dict(os.environ,GITHUB_ACTIONS="true"), self.assertRaises(ValueError):
            i.diagnosticar_consumo(self.raiz)

    def test_diagnostico_nunca_instala(self):
        antes = self.arvore()
        self.assertEqual(0,self.executar("--consumo","diagnostico").returncode)
        self.assertNotEqual(0,self.executar("--consumo","diagnostico","--aplicar").returncode)
        self.assertEqual(antes,self.arvore())
        self.assertEqual(0,self.executar("--aplicar").returncode)
        self.assertTrue((self.raiz/i.BASE/"mirror.py").is_file())
