# GuinalzID/mirroring-from-free-to-paid · FT-032 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import atualizar as a
from test_ciclo import API, CONFIG, M

N = "config/versoes.json"
CAMPOS = {"/versao":"versao", "/zipSha256":"zip", "/componentes/motor":"sha256:mirror.py"}
MAPA = {"arquivo":N,"campos":CAMPOS}


def conteudo(v="0.0.7", motor=b"antigo"):
    obj = {"versao":v, "zipSha256":a.digest(v.encode()), "componentes":{"motor":a.digest(motor)}, "dados":"ação"}
    return (json.dumps(obj,indent=3,ensure_ascii=False).replace("\n","\r\n")+"\r\n").encode()


class Par(API):
    def __init__(self):
        super().__init__()
        self.conteudos = {self.refs["origem"]:conteudo()}
        self.arvores[self.refs["origem"]].update(a.blobs({N:conteudo()}))
        self.efeitos = []

    def arquivo(self,lado,n,sha):
        if n==N:
            return self.conteudos[sha]
        return super().arquivo(lado,n,sha)

    def baixar(self,v):
        arqs,meta = super().baixar(v)
        meta["zip"] = a.digest(v.encode())
        return arqs,meta

    def commit(self,lado,branch,antes,arquivos,titulo):
        assert self.refs[lado]==antes and set(arquivos)==({M,N} if lado=="origem" else {M})
        rev = str(len(self.efeitos)+1)*40
        self.efeitos.append((lado,arquivos))
        self.refs[lado] = rev
        self.arvores[rev] = self.arvores[antes] | a.blobs(arquivos)
        if lado=="origem":
            self.conteudos[rev]=arquivos[N]
            if self.interromper:
                self.interromper=False
                raise TimeoutError
        return rev


class Integridade(unittest.TestCase):
    def setUp(self):
        self.c = deepcopy(CONFIG)
        self.c["origem"]["integridade"] = deepcopy(MAPA)
        self.api = Par()
        self.e = {}

    def ciclo(self,simular=False):
        return a.reconciliar(self.c,self.api,self.e,lambda:None,simular=simular)

    def test_simulacao_mesmo_commit_hook_e_repeticao(self):
        self.c["hooks"]["testar"]=[sys.executable,"-I","-B","-c",
            "import json,hashlib,pathlib;p=pathlib.Path;"
            "j=json.loads(p('origem/config/versoes.json').read_bytes());"
            "assert j['componentes']['motor']==hashlib.sha256(p('mirror.py').read_bytes()).hexdigest()"]
        r=self.ciclo(True)
        self.assertEqual(set(r["plano"]["origem"]["alterar"]),{N,M})
        self.assertFalse(self.e or self.api.efeitos)
        self.ciclo()
        self.assertEqual(self.api.efeitos[1],("origem",{M:b"novo",N:conteudo("0.0.8",b"novo")}))
        self.assertEqual(self.ciclo()["resultado"],"sem alteracoes")
        self.assertEqual(len(self.api.efeitos),2)

    def test_formato_plano_e_duplicata(self):
        b=b'{ "v":"0.0.6", "outro":"0.0.6" }\n'
        self.assertEqual(a.ajustar(b,{"/v":"versao"},{"versao":"0.0.6"},{"versao":"0.0.9"}),
                         b.replace(b"0.0.6",b"0.0.9",1))
        for dado in (b'{"v":"1","v":"1"}',b'{"v":"1","token":"x"}',b'{"v":"0"}',b'{"outro":"1"}'):
            self.assertRaises(ValueError,a.ajustar,dado,{"/v":"versao"},{"versao":"1"},{"versao":"2"})

    def test_modulo_ausente_nao_muda_referencias(self):
        self.api.novo=b"antigo"
        for _ in range(2):
            self.assertEqual(self.ciclo()["resultado"],"sem alteracoes")
        self.assertEqual(self.e["referencias"]["origem"]["versao"],"0.0.7")
        self.assertEqual(self.e["examinada"],"0.0.8")
        self.assertFalse(self.api.efeitos)

    def test_bloqueios(self):
        for n in (".github/workflows/a.json","../a.json","chave.pem","a.js","credentials.json",
                  "destino.json","a/.git/x.json","package.json","A:/x.json"):
            with patch.dict(self.c["origem"]["integridade"],arquivo=n):
                self.assertRaises(a.Bloqueio,self.ciclo)
        for modo in ("100755","120000","160000"):
            self.api.arvores[self.api.refs["origem"]][N][0]=modo
            self.assertRaises(a.Bloqueio,self.ciclo)
        self.api.arvores[self.api.refs["origem"]][N]=["100644","0"*40]
        self.assertRaisesRegex(a.Bloqueio,"BLOB_INTEGRIDADE",self.ciclo)
        self.assertFalse(self.api.efeitos)

    def test_retomada_e_concorrencia(self):
        self.api.interromper=True
        self.assertRaises(TimeoutError,self.ciclo)
        atual=self.api.arvores[self.api.refs["origem"]]
        with patch.dict(atual,a.blobs({N:b"concorrente"})):
            self.assertRaisesRegex(a.Bloqueio,"INVENTARIO",self.ciclo)
        self.assertEqual(self.ciclo()["resultado"],"confirmado")
        self.assertEqual(len(self.api.efeitos),2)

    def test_reversao_conjunta(self):
        self.c["hooks"]["pos"]=[sys.executable,"-I","-c","raise SystemExit(1)"]
        self.assertRaisesRegex(a.Bloqueio,"HOOK_POS",self.ciclo)
        self.assertEqual(self.api.efeitos[2],("origem",{N:conteudo(),M:b"antigo"}))
        self.assertEqual(self.api.efeitos[3],("destino",{M:b"antigo"}))

    def test_pre_migracao(self):
        self.c.update(pre_migracao=True,modo="pr",aprovacao=True)
        self.c["origem"].update(componentes=[])
        del self.c["origem"]["integridade"]
        self.c["destino"]["componentes"]=["mirror.py"]
        self.api.arquivo=Mock(side_effect=AssertionError)
        del self.api.refs["origem"]
        self.api.identidade=lambda k:self.assertEqual(k,"destino")
        self.api.propor=Mock(return_value=3)
        self.assertEqual(self.ciclo()["pr"],3)
        self.api.propor.assert_called_once()
        self.assertFalse(self.api.efeitos)
        for opcoes in (dict(aprovacao=False),dict(modo="automatico"),dict(entrega="publicacao")):
            with patch.dict(self.c,opcoes):
                self.assertRaises(a.Bloqueio,self.ciclo)

    def test_diagnostico_e_regra_linear(self):
        with tempfile.TemporaryDirectory() as pasta:
            self.assertRaises(a.Bloqueio,a.ciclo,self.c,Path(pasta),True,diagnostico=True)
            self.assertFalse(list(Path(pasta).iterdir()))
        g=a.Github(self.c,True)
        self.assertRaises(a.Bloqueio,g.api,"destino","graphql",{"query":"mutation {x}"})
        regra=dict(isAdminEnforced=True,requiresLinearHistory=True,allowsDeletions=False,allowsForcePushes=False,
                   requiresApprovingReviews=False,requiresStatusChecks=False,requiresCommitSignatures=False,
                   requiresConversationResolution=False,requiresDeployments=False,restrictsPushes=False,
                   lockBranch=False,requiresCodeOwnerReviews=False)
        dados=dict(data=dict(repository=dict(ref=dict(branchProtectionRule=regra))))
        g.api=lambda lado,path,*args:dados if path=="graphql" else []
        a.protecao_linear(g,"destino","main")
        for k,v in regra.items():
            with patch.dict(regra,{k:not v}):
                self.assertRaises(a.Bloqueio,a.protecao_linear,g,"destino","main")

    def test_checkpoint(self):
        remoto=Mock()
        remoto.api.return_value={"object":{"sha":"a"*40}}
        remoto.arquivo.return_value=b"{}\n"
        remoto.arvore.return_value=a.blobs({"estado.json":b"{}\n"})
        env=dict(GITHUB_REPOSITORY="D/O_P",GITHUB_ACTIONS="true",GITHUB_REPOSITORY_ID="2",
                 GITHUB_REF="refs/heads/main",GITHUB_EVENT_NAME="schedule")
        with patch.object(os,"environ",env),patch.object(a,"Github",return_value=remoto):
            d=a.Diario(self.c)
            d.salvar()
            remoto.commit.assert_not_called()
            d.estado["fase"]="pronta"
            remoto.api.return_value={"object":{"sha":"b"*40}}
            self.assertRaisesRegex(a.Bloqueio,"CONCORRENCIA_ESTADO",d.salvar)
            remoto.commit.assert_not_called()
            env["GITHUB_EVENT_NAME"]="push"
            self.assertRaisesRegex(a.Bloqueio,"ANFITRIAO",a.Diario,self.c)

    def test_repeticao_sem_download_e_sem_gravacao(self):
        for candidato in (b"antigo",b"novo"):
            self.setUp()
            self.api.novo=candidato
            self.ciclo()
            salvar=Mock()
            recibo=deepcopy(self.e)
            with patch.object(self.api,"baixar",side_effect=AssertionError) as download:
                for _ in range(2):
                    r=a.reconciliar(self.c,self.api,self.e,salvar)
                    self.assertTrue(r["leve"])
                self.assertEqual(self.e,recibo)
                salvar.assert_not_called()
                download.assert_not_called()
                with patch.object(self.api,"tag",return_value="f"*40):
                    self.assertRaisesRegex(a.Bloqueio,"RELEASE_ALTERADA",self.ciclo)
                with patch.dict(self.e["plano"]["origem"],depois="0"*64):
                    self.assertRaisesRegex(a.Bloqueio,"RECIBO_INVALIDO",self.ciclo)
            with patch.object(self.api,"baixar",wraps=self.api.baixar) as revisar:
                a.reconciliar(self.c,self.api,self.e,salvar,retomar=True)
                self.assertTrue(revisar.called)

    def test_consulta_agendada_sem_zip(self):
        import consulta
        self.ciclo()
        e=self.e
        meta=e["release"]
        meta.update(anexo=2,id=3,bytes=1000,zip="1"*64)
        e["selo"]=a.selo(e)
        tag=meta["tag"]
        env=dict(GITHUB_REPOSITORY="D/O_P",GITHUB_ACTIONS="true",GITHUB_REPOSITORY_ID="2",
                 GITHUB_REF="refs/heads/main",GITHUB_EVENT_NAME="schedule")
        anexo=dict(id=2,size=1000,digest="sha256:"+meta["zip"],state="uploaded",
                   name="guinalzid-mirroring-from-free-to-paid-0.0.8.zip")
        acessos=[]
        def ler(lado,repo,path):
            acessos.append(path)
            if path=="/releases/latest":
                return dict(id=3,tag_name="v0.0.8",draft=False,prerelease=False,target_commitish=tag,assets=[anexo])
            if path.startswith("/git/trees/"):
                return dict(truncated=False,tree=[dict(size=1200,type="blob",mode="100644",path="estado.json",sha="a"*40)])
            if path.startswith("/git/blobs/"):
                return dict(sha="a"*40,encoding="base64",content=a.base64.b64encode(a.serializar(e)))
            if path=="":
                return dict(full_name=repo,id=self.c[lado]["id"],default_branch="main",archived=False,private=True,fork=False)
            if path.startswith("/git/ref/"):
                return {"object":dict(type="commit",sha=tag if lado=="fonte" else self.api.refs[lado])}
            self.fail(path)
        self.assertEqual(consulta.consultar(self.c,env,ler),"sem_alteracoes")
        self.assertEqual(acessos[0],"/releases/latest")
        self.assertFalse(any("/assets/" in p for p in acessos))
        with patch.dict(anexo,id=10):
            self.assertRaises(ValueError,consulta.consultar,self.c,env,ler)
        with patch.dict(e,pendente={"tentativas":1}):
            self.assertEqual(consulta.consultar(self.c,env,ler),"reconciliar")
        with patch.dict(env,GITHUB_EVENT_NAME="workflow_dispatch"):
            self.assertEqual(consulta.consultar(self.c,env,ler),"reconciliar")
        self.assertRaises(OSError,consulta.consultar,self.c,env,Mock(side_effect=OSError))
