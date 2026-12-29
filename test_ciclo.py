# GuinalzID/mirroring-from-free-to-paid · FT-030 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from copy import deepcopy
from io import BytesIO
import json
import os
import subprocess
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import atualizar as a
import instalar
from montar import montar

M = instalar.relativo_modelo("mirror.py")
P = instalar.relativo_modelo("push.yml")
JSON = a.motor.CONFIG
CONFIG = dict(esquema=1, ativo=True, pausa=False, modo="automatico", aprovacao=False,
              canal="estavel", intervalo=600, espera=60, incompativel="bloquear", entrega="controle",
              instalada="0.0.7", fonte=dict(repo="F/B", id=3),
              destino=dict(repo="D/O_P",id=2,branch="main",componentes=["mirror.py","publish.yml"]),
              origem=dict(repo="O/P",id=1,branch="main",componentes=["mirror.py","push.yml"]),
              hooks={"testar":[sys.executable,"-I","-B","-c","pass"]})


def metadados(b):
    return {"size":len(b),"sha256":a.digest(b)}


class API:
    def __init__(self):
        self.refs = {"origem":"a"*40, "destino":"b"*40}
        self.arvores = {x:a.blobs({M:b"antigo", "hook.yml":b"local"}) for x in self.refs.values()}
        self.versoes = ["0.0.7","0.0.8"]
        self.ops = []
        self.novo = b"novo"
        self.interromper = False

    def identidade(self,lado):
        pass

    def ponta(self,lado):
        return self.refs[lado]

    def releases(self):
        return self.versoes

    def tag(self,v):
        return str(a.numero(v)[-1])*40

    def conferir_publicacao(self,meta):
        a.exigir(meta["tag"]==self.tag(meta["versao"]),"RELEASE_ALTERADA")

    def baixar(self,v):
        return {"mirror.py":b"antigo" if v=="0.0.7" else self.novo,"transicao.py":("# "+v).encode()},dict(versao=v,tag=self.tag(v))

    def arquivo(self,lado,n,sha):
        return json.dumps(dict(origem="O/P",origem_id=1,destino="D/O_P",destino_id=2,
                               perfil="artefatos",publicar=False)).encode()

    def arvore(self,lado,sha):
        return self.arvores[sha]

    def commit(self,lado,branch,antes,arquivos,titulo):
        assert branch=="main" and self.refs[lado]==antes and set(arquivos)=={M}
        self.ops.append(lado)
        rev = str(len(self.ops))*40
        self.arvores[rev] = self.arvores[antes] | a.blobs(arquivos)
        self.refs[lado] = rev
        if self.interromper:
            self.interromper = False
            raise TimeoutError
        return rev


class TestCiclo(unittest.TestCase):
    def setUp(self):
        self.api = API()
        self.c = deepcopy(CONFIG)
        self.e = {}

    def ciclo(self,**args):
        return a.reconciliar(self.c,self.api,self.e,lambda:None,**args)

    def test_pacote(self):
        for i in range(3,9):
            v = "0.0."+str(i)
            b = montar(v) if i==8 else next(Path("dist/releases/v"+v).glob("*.zip")).read_bytes()
            self.assertIn("mirror.py",a.pacote(b,v,metadados(b)))
            self.assertRaisesRegex(a.Bloqueio,"ZIP",a.pacote,b+b"x",v,metadados(b))
        out = BytesIO()
        with ZipFile(BytesIO(b)) as z, ZipFile(out,"w") as alterado:
            for nome in z.namelist():
                alterado.writestr(z.getinfo(nome),z.read(nome)+(b"!" if nome.endswith("/mirror.py") else b""))
        mau = out.getvalue()
        self.assertRaisesRegex(a.Bloqueio,"MIGRACAO",a.pacote,mau,v,metadados(mau))

    def test_reconciliacao_duplicada_e_modulo_ausente(self):
        self.api.novo=b"antigo"
        self.assertEqual(self.ciclo()["resultado"],"sem alteracoes")
        self.assertEqual(self.e["examinada"],"0.0.8")
        self.assertEqual(self.e["instalada"],"0.0.7")
        self.assertFalse(self.api.ops)
        self.c["fixar"]="0.0.7"
        self.assertRaisesRegex(a.Bloqueio,"DOWNGRADE",self.ciclo)

    def test_descoberta_apos_evento_perdido(self):
        self.api.versoes=["0.0.7"]
        self.ciclo()
        self.api.versoes+=["0.0.8","0.0.8"]
        self.assertEqual(self.ciclo(simular=True)["resultado"],"simulacao")
        self.assertFalse(self.api.ops)
        self.assertEqual(self.ciclo()["resultado"],"confirmado")
        self.assertEqual(self.ciclo()["resultado"],"sem alteracoes")
        self.assertEqual(self.api.ops,["destino","origem"])
        for ref in self.api.refs.values():
            self.assertNotIn(P,self.api.arvores[ref])
            self.assertEqual(self.api.arvores[ref]["hook.yml"],a.blobs({"x":b"local"})["x"])

    def test_interrupcao_apos_commit_e_retomada(self):
        self.api.interromper=True
        self.assertRaises(TimeoutError,self.ciclo)
        self.assertEqual(self.api.ops,["destino"])
        self.ciclo()
        self.assertEqual(self.api.ops,["destino","origem"])

    def test_mudanca_concorrente(self):
        self.api.interromper=True
        self.assertRaises(TimeoutError,self.ciclo)
        self.api.arvores[self.api.refs["destino"]].update(a.blobs({"local.txt":b"novo"}))
        self.assertRaisesRegex(a.Bloqueio,"INVENTARIO",self.ciclo)
        self.assertEqual(self.api.ops,["destino"])

    def test_reverter_por_avanco(self):
        self.c["hooks"]["pos"]=[sys.executable,"-I","-c","exit(1)"]
        self.assertRaisesRegex(a.Bloqueio,"HOOK_POS",self.ciclo)
        self.assertEqual(self.api.ops,["destino","origem","origem","destino"])
        for ref in self.api.refs.values():
            self.assertEqual(self.api.arvores[ref][M],a.blobs({M:b"antigo"})[M])

    def test_pausa_pin_permissoes_aprovacao(self):
        self.c["pausa"]=True
        self.assertEqual(self.ciclo()["resultado"],"pausado")
        self.c.update(pausa=False,fixar="0.0.7")
        self.ciclo()
        del self.c["fixar"]
        self.c["aprovacao"]=True
        with patch.object(self.api,"propor",create=True,return_value=42):
            r=self.ciclo()
            self.assertEqual((r["pr"],r["lado"]),(42,"destino"))
        self.assertFalse(self.api.ops)
        self.c["aprovacao"]=False
        with patch.object(os,"environ",{}):
            self.assertRaisesRegex(a.Bloqueio,"CREDENCIAL",a.Github(self.c).releases)
        with patch.object(a.Github,"api",return_value={"protected":True,"name":"main"}):
            self.assertRaisesRegex(a.Bloqueio,"BRANCH_PROTEGIDA",a.Github(self.c).ponta,"origem")

    def test_recusa_antes_de_escrever(self):
        self.c["esquema"]=2
        self.assertRaisesRegex(a.Bloqueio,"CONFIGURACAO",self.ciclo)
        self.c["esquema"]=1
        self.api.arvores[self.api.refs["origem"]].update(a.blobs({M:b"local"}))
        self.assertRaisesRegex(a.Bloqueio,"DIVERGENTE",self.ciclo)
        self.assertFalse(self.api.ops)

    def test_hook_timeout_sem_credencial(self):
        with patch.object(os,"environ",{"ATUALIZAR_ORIGEM":"nao-repassar","GH_TOKEN":"teste"}):
            with patch.object(subprocess,"run",side_effect=subprocess.TimeoutExpired("teste",1)) as p:
                self.assertRaises(subprocess.TimeoutExpired,self.ciclo)
                self.assertFalse({"ATUALIZAR_ORIGEM","GH_TOKEN"} & p.call_args.kwargs["env"].keys())
        self.assertFalse(self.api.ops)

    def test_modo_link_e_colisao(self):
        for modo in ("120000","100755","160000"):
            with self.subTest(modo=modo):
                self.api.arvores[self.api.refs["destino"]][M][0]=modo
                self.assertRaisesRegex(a.Bloqueio,"DIVERGENTE",self.ciclo)
        self.api.arvores[self.api.refs["destino"]][M][0]="100644"
        self.api.arvores[self.api.refs["origem"]][M.upper()]=["100644","f"*40]
        self.assertRaisesRegex(a.Bloqueio,"COLISAO",self.ciclo)
        self.assertFalse(self.api.ops)

    def test_falta_de_permissao_no_destino(self):
        with patch.object(self.api,"commit",side_effect=a.Bloqueio("API_DESTINO_ESCRITA")):
            for tentativa in range(3):
                self.assertRaisesRegex(a.Bloqueio,"API_DESTINO_ESCRITA",self.ciclo)
            self.assertRaisesRegex(a.Bloqueio,"LIMITE_TENTATIVAS",self.ciclo)
        self.assertFalse(self.api.ops)
        self.assertEqual(self.ciclo(retomar=True)["resultado"],"confirmado")

    def test_contrato_do_hook_e_esquema(self):
        self.c["hooks"]["pos"]=[sys.executable,"-I","-B","-c",
            'import json,sys;p=json.load(sys.stdin);assert set(p["plano"]["pontas"])=={"origem","destino"}']
        self.assertEqual(self.ciclo()["resultado"],"confirmado")
        self.api.versoes.append("0.1.0")
        self.assertRaisesRegex(a.Bloqueio,"MIGRACAO_NECESSARIA",self.ciclo)
        self.assertEqual(self.api.ops,["destino","origem"])

    def test_prova_sem_publicacao(self):
        self.c["entrega"]="replica"
        cfg = a.motor.configuracao(self.api.arquivo(None,None,None))[0]
        rep = "e"*40
        tree = "a"*40
        pai = "b"*40
        cfg["branch_destino"]="pacote"
        bruto = a.serializar(cfg)
        def api(lado,caminho):
            if caminho.startswith("/git/ref/"):
                return {"object":{"sha":rep}}
            if caminho.startswith("/git/commits/"):
                return dict(sha=rep,tree=dict(sha=tree),parents=[dict(sha=pai)],
                            message=a.motor.mensagem(cfg,self.api.refs["origem"],tree,pai))
            self.assertTrue(caminho.startswith("/git/trees/"))
            return dict(sha=tree,truncated=False,tree=[dict(path=JSON,mode="100644",type="blob",sha=a.motor.objeto(bruto))])
        with patch.object(self.api,"api",api,create=True),patch.object(self.api,"arquivo",return_value=bruto):
            self.assertEqual(a.prova(self.c,self.api,cfg,bruto,self.api.refs),dict(replica=rep,arvore=tree))

    def test_projeto_assincrono_preserva_supervisor(self):
        """Origem avançada com base íntegra. A manutenção continua aguardando o hook do destino."""
        self.c["entrega"] = "publicacao"
        cfg = dict(origem="O/P", origem_id=1, destino="D/O_P", destino_id=2,
                   perfil="projeto", publicar=True, politica="volume", aguardar=False)
        bruto = a.serializar(cfg)
        rep, tree, pai = "e"*40, "f"*40, "c"*40
        self.api.versoes = ["0.0.7"]
        with patch.object(self.api, "arquivo", return_value=bruto):
            self.ciclo()
        antiga = self.api.refs["origem"]
        atual = self.api.refs["origem"] = "d"*40
        self.api.arvores[atual] = self.api.arvores[antiga] | a.blobs({"conteudo.txt": b"novo"})
        self.api.versoes.append("0.0.8")

        def leitura(lado, caminho):
            self.assertEqual(lado, "destino")
            if caminho.startswith("/git/ref/"):
                return {"object": {"sha": rep}}
            if caminho.startswith("/git/commits/"):
                return dict(sha=rep, tree=dict(sha=tree), parents=[dict(sha=pai)],
                            message=a.motor.mensagem(cfg, self.api.refs["origem"], tree, pai))
            if caminho.startswith("/git/trees/"):
                return dict(sha=tree, truncated=False, tree=[dict(path=JSON, mode="100644",
                            type="blob", sha=a.motor.objeto(bruto))])
            self.assertTrue(caminho.startswith("/actions/workflows/"))
            return dict(workflow_runs=[dict(display_title="publish-"+rep,
                                            head_sha=self.api.refs["destino"], id=42)])

        with patch.object(self.api, "api", leitura, create=True), patch.object(self.api, "arquivo", return_value=bruto), \
                patch.object(a.motor, "acompanhar", side_effect=[TimeoutError, None]) as acompanhar:
            self.assertEqual(self.ciclo(simular=True)["plano"]["origem"]["base"], atual)
            with patch.dict(self.api.arvores[atual], a.blobs({M: b"adiantado"})):
                self.assertRaisesRegex(a.Bloqueio, "DIVERGENTE_mirror.py", self.ciclo)
            self.assertEqual(self.api.ops, [])
            self.assertRaises(TimeoutError, self.ciclo)
            self.assertIn("pendente", self.e)
            self.assertEqual(self.ciclo()["recibo"]["run"], 42)
            self.assertEqual(self.api.ops, ["destino", "origem"])
            self.assertEqual(acompanhar.call_count, 2)
            self.assertTrue(acompanhar.call_args.kwargs["projeto"])
