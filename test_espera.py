# GuinalzID/mirroring-from-free-to-paid · FT-022 · RCF.md
# SPDX-License-Identifier: MPL-2.0
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from workflows import mirror as m

SHA = "a"*40
CFG = dict(origem="O/P", origem_id=1, destino="D/O_P", destino_id=2, perfil="projeto", publicar=True)


class Espera(unittest.TestCase):
    def test_contrato(self):
        for valor in (60, 610, 3600):
            cfg = dict(CFG, espera_segundos=valor)
            self.assertEqual(m.configuracao(json.dumps(cfg).encode())[0], cfg)
        for valor in (59, 3601, None, True, "610", 610.5, -1):
            self.assertRaisesRegex(m.Recusa, "ESPERA", m.configuracao, json.dumps(dict(CFG, espera_segundos=valor)).encode())
        self.assertRaises(m.Recusa, m.configuracao, json.dumps(dict(CFG, perfil="pages", espera_segundos=60)).encode())
        self.assertIn("timeout-minutes: 80", Path("workflows/mirror-reusable.yml").read_text(encoding="utf-8"))

    def setUp(self):
        self.tempo = 0
        self.run = dict(id=8, event="workflow_dispatch", display_title="publish-"+SHA, head_branch="main",
                        path=".github/workflows/"+m.FLUXOS["projeto"], conclusion="success")
        self.confere = Mock()
        for chave, funcao in (("monotonic", lambda: self.tempo), ("sleep", self.avancar)):
            p = patch.object(m.time, chave, funcao)
            p.start()
            self.addCleanup(p.stop)

    def avancar(self, segundos):
        self.tempo += segundos

    def api(self, caminho):
        if caminho == "":
            return dict(id=2, private=True, full_name="D/O_P", default_branch="main")
        estado = "queued" if self.tempo < 40 else "in_progress" if self.tempo < 610 else "completed"
        run = dict(self.run, status=estado)
        if "?" in caminho:
            return {"workflow_runs": [run]}
        self.assertEqual(caminho, "/actions/runs/8")
        return run

    def aguardar(self, **opcoes):
        m.acompanhar(self.api, 8, SHA, None, self.confere, projeto=True, **opcoes)

    def test_fila_610_e_retomada_sem_post(self):
        self.assertRaises(TimeoutError, self.aguardar)
        self.assertEqual(self.tempo, 600)
        self.confere.assert_not_called()
        self.assertEqual(m.disparar(self.api, CFG, SHA, self.confere), 8)
        self.aguardar(limite=60)
        self.assertEqual(self.tempo, 610)
        self.assertEqual(m.disparar(self.api, CFG, SHA, self.confere), 8)
        self.tempo = 0
        self.aguardar(limite=900)
        self.assertEqual(self.tempo, 610)

    def test_expiracao_na_fila_e_na_confirmacao(self):
        for limite in (30, 609, 610):
            self.tempo = 0
            self.assertRaises(TimeoutError, self.aguardar, limite=limite)
            self.assertEqual(self.tempo, limite)
        self.confere.side_effect = lambda: self.avancar(60)
        self.assertRaises(TimeoutError, self.aguardar, limite=60)

    def test_identidade_resultado_e_pontas(self):
        self.tempo = 610
        for campo, valor in [("conclusion","failure"), ("conclusion","cancelled"), ("event","push"),
                             ("id",9), ("display_title","publish-"+"b"*40), ("path","falso")]:
            with patch.dict(self.run, {campo: valor}):
                self.assertRaises(ValueError, self.aguardar)
        self.confere.assert_not_called()
        self.confere.side_effect = ValueError("superada")
        self.assertRaisesRegex(ValueError, "superada", self.aguardar)
