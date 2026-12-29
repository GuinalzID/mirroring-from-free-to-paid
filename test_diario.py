# GuinalzID/mirroring-from-free-to-paid · FT-040 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from copy import deepcopy
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

import atualizar as a
from test_integridade import CONFIG, MAPA, Par

AMBIENTE = dict(GITHUB_REPOSITORY="D/O_P",GITHUB_ACTIONS="true",GITHUB_REPOSITORY_ID="2",
                GITHUB_REF="refs/heads/main",GITHUB_EVENT_NAME="workflow_dispatch")
REF = "refs/heads/mirror-estado-1-2"
ALVO = dict(sha="c"*40,type="commit")
RAMO = [dict(ref=REF,object=ALVO)]


class Diagnostico(TestCase):
    def setUp(self):
        self.c = deepcopy(CONFIG)
        self.c["origem"]["integridade"] = deepcopy(MAPA)
        self.api = Par()
        self.e = {}

    def simular(self,refs=RAMO,local=False,troca=False,extra=False):
        diario = Mock()
        bruto = a.serializar(self.e)+b"\n"
        diario.arquivo.return_value=bruto
        diario.arvore.return_value=a.blobs({"estado.json":bruto})
        if extra:
            diario.arvore.return_value.update(a.blobs({"extra":b"x"}))
        diario.api.side_effect = [refs,dict(object=ALVO),dict(object=dict(sha="b"*40) if troca else ALVO)] if refs!=[] else [[],RAMO if troca else []]
        snapshot = deepcopy((self.api.efeitos,self.api.refs,self.e))
        with patch.dict(os.environ,{} if local else AMBIENTE,clear=True), \
             patch.object(a,"Github",side_effect=[diario,self.api]) as construir, \
             patch.object(a.Diario,"salvar",side_effect=AssertionError), \
             patch.object(a,"executar_hook",side_effect=AssertionError):
            try:
                r = a.ciclo(self.c,None,False,diagnostico=local,remoto=not local,
                            anfitriao="destino" if local else None)
                self.assertEqual(construir.call_args_list[0].kwargs["diagnostico"],local)
                self.assertEqual(construir.call_args_list[1].args[1],local)
                return r
            finally:
                self.assertEqual(snapshot,(self.api.efeitos,self.api.refs,self.e))
                diario.commit.assert_not_called()
                self.assertTrue(all(len(c.args)==2 for c in diario.api.call_args_list))

    def aplicar(self):
        return a.reconciliar(self.c,self.api,self.e,lambda:None)

    def test_antes_de_iniciar_e_vazio(self):
        r = self.simular([])
        self.assertEqual(r,self.simular())
        self.assertEqual(r["plano"],self.aplicar()["plano"])
        self.assertIn("diagnostico) args=(--estado-github)",Path("workflows/atualizar.yml").read_text(encoding="utf-8"))

    def test_confirmado_e_referencias_efetivas(self):
        for novo in (b"antigo",b"novo"):
            self.setUp()
            self.api.novo=novo
            self.aplicar()
            self.api.versoes.append("0.0.9")
            r=self.simular()
            self.assertEqual(r,self.simular(local=True))
            self.assertEqual(r["anterior"],"0.0.8")
            self.assertEqual(r["plano"],self.aplicar()["plano"])

    def test_pendente(self):
        self.api.interromper=True
        self.assertRaises(TimeoutError,self.aplicar)
        r=self.simular()
        self.assertTrue(r["pendente"])
        self.assertEqual(r["plano"],self.aplicar()["plano"])

    def test_recusas(self):
        for refs in (PermissionError(),None,{},[dict(ref=REF+"-pre",object=ALVO)]):
            with self.assertRaises((PermissionError,ValueError)):
                self.simular(refs)
        self.assertRaises(a.Bloqueio,self.simular,extra=True)
        for refs in ([],RAMO):
            self.assertRaisesRegex(a.Bloqueio,"CONCORRENCIA_ESTADO",self.simular,refs,troca=True)
        self.aplicar()
        self.e["selo"]="a"*64
        self.assertRaisesRegex(a.Bloqueio,"RECIBO_INVALIDO",self.simular)
        del self.e["selo"]
        self.assertRaisesRegex(a.Bloqueio,"ESTADO_INVALIDO",self.simular)
        self.assertRaises(a.Bloqueio,a.ciclo,self.c,None,True,anfitriao="destino")
