# GuinalzID/mirroring-from-free-to-paid · FT-046 · RCF.md
# SPDX-License-Identifier: MPL-2.0
import os
import unittest
from unittest.mock import patch
from tools import ensaio_delta as lab

PAR = dict(origem="O/P", destino="D/O_P", origem_id=1, destino_id=2)


class Acessos(unittest.TestCase):
    def test_credencial_por_ponta(self):
        with patch.dict(os.environ,dict(ORIGIN_TOKEN="o", MIRROR_TOKEN="d", GH_TOKEN="outra",
                                        GITHUB_TOKEN="outra", GH_DEBUG="api"),clear=True):
            for lado, chave in (("origem","o"),("destino","d")):
                self.assertEqual(lab.ambiente(lado),{"GH_TOKEN":chave, "GH_PROMPT_DISABLED":"1"})
        with patch.dict(os.environ,dict(MIRROR_TOKEN="d"),clear=True):
            self.assertEqual(lab.ambiente("origem"),{"GH_PROMPT_DISABLED":"1"})

    def verificar(self, paginas, disjuntos=True):
        def api(cfg, lado, path, *args):
            if not path:
                return dict(full_name=cfg[lado],id=cfg[lado+"_id"],private=True,fork=False,archived=False)
            self.assertEqual(path, "/collaborators?affiliation=all&per_page=100")
            self.assertEqual(args, ("--paginate","--slurp"))
            return [[{"id":10}]] if lado=="origem" else paginas
        with patch.object(lab,"consultar",side_effect=api):
            return lab.intersecao(PAR,disjuntos)

    def test_comum_na_ultima_pagina(self):
        paginas = [[{"id":20}], [{"id":10}]]
        with self.assertRaisesRegex(ValueError, "Colaborador comum"):
            self.verificar(paginas)
        self.assertEqual(self.verificar(paginas,False),[{10},{10,20}])
        self.assertEqual(self.verificar([[{"id":20}]]),[{10},{20}])

    def test_ausencia_de_evidencia(self):
        for paginas in ([], [[]], [[{"id":True}]], [[{"id":2}],[{"id":2}]]):
            self.assertRaises(ValueError,self.verificar,paginas)
        with patch.object(lab,"consultar",side_effect=PermissionError):
            self.assertRaises(PermissionError,lab.intersecao,PAR,True)

    def test_bloqueio_antes_da_escrita(self):
        args=["ensaio","--origem","O/P","--origem-id","1","--destino","D/O_P","--destino-id",
              "2","--exigir-sem-colaborador-comum","--criar-branches-de-teste"]
        with patch("sys.argv",args),patch.object(lab,"intersecao",side_effect=ValueError), \
             patch.object(lab,"medir") as medir:
            self.assertRaises(ValueError,lab.main)
            medir.assert_not_called()
