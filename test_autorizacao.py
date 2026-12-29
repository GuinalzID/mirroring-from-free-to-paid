# GuinalzID/mirroring-from-free-to-paid · FT-036 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from copy import deepcopy
import os
import subprocess
import unittest
from unittest.mock import patch
import atualizar as a
from test_ciclo import CONFIG


class Autorizacao(unittest.TestCase):
    def setUp(self):
        self.c=deepcopy(CONFIG)
        self.g=a.Github(self.c)

    def test_operacao(self):
        for operacao,esperado in (("query","LEITURA"),("mutation","ESCRITA")):
            resposta=subprocess.CompletedProcess([],1,b'{"errors":[{"type":"FORBIDDEN","message":"privado"}]}',b"")
            with patch.object(os,"environ",{"ATUALIZAR_DESTINO":"teste"}),patch.object(subprocess,"run",return_value=resposta):
                self.assertRaisesRegex(a.Bloqueio,"^API_DESTINO_"+esperado+"_GRAPHQL_FORBIDDEN$",
                                       self.g.api,"destino","graphql",{"query":operacao+"($x: String!) { x }"})

    def test_recusa_parcial_e_sem_credencial_no_log(self):
        for codigo,body,err,motivo in ((0,b'{"data":null,"errors":[{}]}',b"",""),
                                      (1,b"",b"gh: privado (HTTP 403)","_HTTP_403")):
            with patch.object(os,"environ",{"ATUALIZAR_DESTINO":"teste"}),patch.object(subprocess,"run",
                     return_value=subprocess.CompletedProcess([],codigo,body,err)):
                self.assertRaisesRegex(a.Bloqueio,"^API_DESTINO_LEITURA_GRAPHQL"+motivo+"$",
                                       self.g.api,"destino","graphql",{"query":"query($x: String!) { x }"})

    def preparar(self):
        p=self.c["destino"]
        p["protecao_linear"]=True
        b=dict(name="main",protected=True,commit=dict(sha="a"*40),
               protection=dict(enabled=True,required_status_checks=dict(enforcement_level="off",checks=[],contexts=[])))
        r=dict(databaseId=2,isPrivate=True,viewerPermission="WRITE",ref=dict(target=dict(oid="a"*40)))
        def api(lado,path,corpo=None):
            if path=="graphql":
                self.assertNotIn("branchProtectionRule",corpo["query"])
                return dict(data=dict(repository=r))
            if path.startswith("/rules/"):
                return []
            return b
        self.g.api=api
        with patch.object(a,"Github",return_value=self.g),patch.object(self.g,"identidade"),patch.object(a,"protecao_linear") as regra:
            p["atestado_linear"]=a.atestar(self.c,"destino")
            regra.assert_called_once_with(self.g,"destino","main")
        return b,r

    def test_vinculo_atestado(self):
        self.preparar()
        a.validar(self.c)
        self.assertEqual(self.g.ponta("destino"),"a"*40)
        for p,mudanca in ((self.c["origem"],dict(id=45)),(self.c["destino"],dict(branch="master")),
                          (self.c,dict(espera=300)),(self.c["destino"]["atestado_linear"],dict(sha256="0"*64))):
            with patch.dict(p,mudanca):
                self.assertRaises(a.Bloqueio,self.g.ponta,"destino")
        with patch.object(a.time,"time",return_value=a.time.time()+367*86400):
            self.assertRaisesRegex(a.Bloqueio,"ATESTADO_INVALIDO",self.g.ponta,"destino")

    def test_agente_bloqueia_deriva(self):
        b,r=self.preparar()
        for p,mudanca in ((b,dict(protected=False)),(r,dict(isPrivate=False)),(r,dict(viewerPermission="READ")),
                          (r["ref"]["target"],dict(oid="b"*40)),(b["protection"],dict(enabled=False)),
                          (b["protection"]["required_status_checks"],dict(contexts=["checks"]))):
            with patch.dict(p,mudanca):
                self.assertRaises(a.Bloqueio,self.g.ponta,"destino")
        with patch.object(self.g,"api",side_effect=[b,[{"type":"pull_request"}]]):
            self.assertRaises(a.Bloqueio,self.g.ponta,"destino")

    def test_sem_atestado_nao_muda_regra(self):
        b,r=self.preparar()
        del self.c["destino"]["atestado_linear"]
        with patch.object(a,"protecao_linear",side_effect=a.Bloqueio("FORBIDDEN")):
            self.assertRaisesRegex(a.Bloqueio,"FORBIDDEN",self.g.ponta,"destino")
