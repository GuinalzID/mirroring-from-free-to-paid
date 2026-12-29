# GuinalzID/mirroring-from-free-to-paid · FT-050 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from copy import deepcopy
import json
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch, Mock
import adesao
import atualizar as a
from test_ciclo import CONFIG, M

BASE, SHA, ANTES, DEPOIS = (c*40 for c in "abcd")
VERSAO = "0.0.14"


def pacote(v, completo=False):
    # Reprodução offline com as distribuições históricas reais, inclusive seus manifestos.
    raiz = Path(__file__).resolve().parent/"dist"/"releases"/("v"+v)
    manifest = a.ler((raiz/"release.json").read_bytes())
    anexo, = [item for item in manifest["assets"] if item["name"].endswith(".zip")]
    bruto = (raiz/anexo["name"]).read_bytes()
    meta = dict(versao=v,commit=manifest["commit"],zip=anexo["sha256"],bytes=len(bruto),
                id=11 if v=="0.0.11" else 14,anexo=123,tag="e"*40)
    return a.pacote(bruto,v,anexo,completo=completo),meta


class Destino:
    def __init__(self,c):
        self.c = c
        self.perm = dict(push=True,pull=True,admin=False)
        self.ponta_atual = SHA
        self.integrado = True
        self.protegido = True
        self.revisoes = {}
        self.visitas = []

    def api(self,lado,path):
        assert lado=="destino"
        self.visitas.append(path)
        if path=="":
            return dict(id=2,full_name="D/O_P",private=True,fork=False,archived=False,
                        default_branch="main",permissions=self.perm.copy())
        if path=="/branches/main":
            return dict(name="main",protected=self.protegido,commit=dict(sha=self.ponta_atual))
        if path=="/pulls/4":
            return dict(number=4,state="closed",merged=self.integrado,merge_commit_sha=SHA,head=dict(sha="7"*40),
                        base=dict(ref="main",repo=dict(id=2)),merged_by=dict(id=5))
        if path=="/git/commits/"+SHA:
            return dict(sha=SHA,parents=[dict(sha=self.pai)])
        if path.startswith("/compare/"):
            return dict(status="ahead",merge_base_commit=dict(sha=path[9:49]))
        raise AssertionError(path)

    def identidade(self,lado):
        assert lado in ("destino","fonte")

    def releases(self):
        return [VERSAO]

    def baixar(self,v,completo=False):
        return pacote(v,completo)

    def arquivo(self,lado,n,sha):
        assert lado=="destino" and n==adesao.PASTA+"politica.json"
        return a.serializar(self.c)

    def ponta(self,lado):
        assert lado=="destino"
        return self.ponta_atual

    def arvore(self,lado,sha):
        assert lado=="destino"
        return self.revisoes[sha]

    def conferir_publicacao(self,meta):
        assert meta==pacote(VERSAO)[1]


class Diario:
    branch = "mirror-estado-1-2-pre"
    leitura = True
    sha = ANTES
    escritas = 0

    def __init__(self,e):
        self.estado = e
        self.original = a.serializar(e)

    def ponta(self):
        return self.sha

    def conferir(self,rev):
        assert rev==ANTES
        return self.original

    def adotar(self,estado):
        self.escritas += 1
        self.estado = estado
        self.sha = DEPOIS


class Adocao(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,GITHUB_ACTIONS="false"))
        self.c = deepcopy(CONFIG)
        self.c.update(pre_migracao=True,modo="pr",aprovacao=True,fonte=a.OFICIAL,hooks={},instalada="0.0.11")
        self.c["origem"]["componentes"]=[]
        self.c["destino"]["componentes"]=["mirror.py","transicao.py"]
        self.api = Destino(self.c)
        self.api.pai = BASE
        self.api.revisoes[BASE] = self.modelos("0.0.11")
        self.api.revisoes[SHA] = self.modelos(VERSAO)
        self.api.ponta_atual = BASE
        e = {}
        with patch.object(self.api,"releases",return_value=["0.0.11"]):
            a.reconciliar(self.c,self.api,e,lambda:None)
        self.d = Diario(e)
        self.api.ponta_atual = SHA

    def modelos(self,v):
        dados = pacote(v)[0]
        return a.blobs({a.instalar.relativo_modelo(n):dados[n] for n in self.c["destino"]["componentes"]}
                       | {"hook.yml":b"conservar"})

    def agente(self,v):
        fonte = pacote(v,True)[0]
        dados = {n:fonte[n] for n in adesao.AGENTE}
        dados["politica.json"] = a.serializar(self.c)
        arqs,modelos = adesao.renderizar(self.c,dados,fonte["workflows/atualizar.yml"].decode())
        return a.blobs(arqs|{adesao.FLUXO:modelos.get("manual",modelos.get("legada"))})

    def ensaio(self,aprovar=None,**kw):
        return a.adotar(self.c,self.api,self.d,4,SHA,VERSAO,aprovar,**kw)

    def test_adotar_repetir_e_diagnosticar(self):
        with self.assertRaisesRegex(a.Bloqueio,"DIVERGENTE_mirror"):
            a.reconciliar(self.c,self.api,self.d.estado,None,simular=True)
        r = self.ensaio()
        self.assertEqual(r["resultado"],"simulacao")
        self.assertEqual(self.d.original,a.serializar(self.d.estado))
        self.assertEqual(self.d.escritas,0)
        self.assertEqual("adotado",self.ensaio(r["aprovacao"])["resultado"])
        self.assertTrue(self.ensaio(r["aprovacao"])["repetido"])
        self.assertEqual(1,self.d.escritas)
        self.assertEqual(self.d.estado["adocao"]["diario"],ANTES)
        self.assertEqual("0.0.11",a.ler(self.d.conferir(ANTES))["instalada"])
        seguinte = a.reconciliar(self.c,self.api,self.d.estado,None,simular=True,retomar=True)
        self.assertEqual([],seguinte["plano"]["destino"]["alterar"])
        self.assertEqual(VERSAO,seguinte["anterior"])

    def test_trocas_adulteracao_e_autoridade(self):
        codigo = self.ensaio()["aprovacao"]
        for attr,val in (("integrado",False),("protegido",False),("perm",dict(push=True,pull=True,admin=True))):
            with patch.object(self.api,attr,val),self.assertRaises(a.Bloqueio):
                self.ensaio(codigo)
        for campo,valor in (("selo","0"*64),("pendente",{}),("politica_verificada","x"),("par","x")):
            with patch.dict(self.d.estado,{campo:valor}),self.assertRaises(a.Bloqueio):
                self.ensaio(codigo)
        for nome in ("hook.yml",M,"novo",a.instalar.relativo_modelo("transicao.py")):
            with patch.dict(self.api.revisoes[SHA],a.blobs({nome:b"extra"})),self.assertRaises(a.Bloqueio):
                self.ensaio(codigo)
        with patch.dict(self.c,pausa=True),self.assertRaises(a.Bloqueio):
            self.ensaio(codigo)
        with self.assertRaisesRegex(a.Bloqueio,"APROVACAO_DIVERGENTE"):
            self.ensaio("f"*64)
        with self.assertRaisesRegex(a.Bloqueio,"VERSAO_INELEGIVEL"):
            a.adotar(self.c,self.api,self.d,4,SHA,"0.0.10")
        self.assertEqual(self.d.escritas,0)

    def test_concorrencia_e_ponta_fora_do_pr(self):
        codigo = self.ensaio()["aprovacao"]
        with patch.object(self.d,"ponta",return_value=DEPOIS),self.assertRaisesRegex(a.Bloqueio,"CONCORRENCIA"):
            self.ensaio(codigo)
        self.api.revisoes[DEPOIS]=self.api.revisoes[SHA]
        self.api.ponta_atual=DEPOIS
        with self.assertRaisesRegex(a.Bloqueio,"APROVACAO_DIVERGENTE"):
            self.ensaio(codigo)
        with patch.object(self.api,"pai",SHA),self.assertRaisesRegex(a.Bloqueio,"PR_DIVERGENTE"):
            self.ensaio()
        self.assertEqual(self.d.escritas,0)

    def test_supervisor_oficial_e_recusa_de_alteracao(self):
        self.api.revisoes[BASE].update(self.agente("0.0.11"))
        self.d.estado["plano"]["destino"]["depois"]=a.digest(a.serializar(self.api.revisoes[BASE]))
        self.d.estado["selo"]=a.selo(self.d.estado)
        self.api.revisoes[SHA].update(self.agente(VERSAO))
        r=self.ensaio()
        with patch.dict(self.api.revisoes[SHA],a.blobs({adesao.FLUXO:b"malicioso"})),self.assertRaises(a.Bloqueio):
            self.ensaio(r["aprovacao"])
        self.assertEqual(self.d.escritas,0)

    def test_supervisor_intermediario_e_publicador_com_prova(self):
        path = a.instalar.relativo_modelo("publish.yml")
        self.api.revisoes[BASE].update(self.agente("0.0.11") | a.blobs({path:pacote("0.0.7")[0]["publish.yml"]}))
        self.api.pai = "7"*40
        self.api.revisoes[self.api.pai] = self.api.revisoes[BASE] | self.agente("0.0.13")
        self.api.revisoes[SHA].update(self.agente(VERSAO) | a.blobs({path:pacote(VERSAO)[0]["publish.yml"]}))
        self.d.estado["plano"]["destino"]["depois"]=a.digest(a.serializar(self.api.revisoes[BASE]))
        self.d.estado["selo"]=a.selo(self.d.estado)
        self.d.original=a.serializar(self.d.estado)
        opcoes = dict(supervisor_base="0.0.13",publicar_base="0.0.7")
        for args in ({},{"supervisor_base":"0.0.13"},{"publicar_base":"0.0.7"},
                     dict(opcoes,publicar_base="0.0.11")):
            with self.assertRaises(a.Bloqueio):
                self.ensaio(**args)
        r = self.ensaio(**opcoes)
        self.assertEqual(0,self.d.escritas)
        with patch.dict(self.api.revisoes[self.api.pai],a.blobs({"hook.yml":b"intruso"})),self.assertRaises(a.Bloqueio):
            self.ensaio(r["aprovacao"],**opcoes)
        with patch.dict(self.api.revisoes[SHA],a.blobs({path:b"intruso"})),self.assertRaises(a.Bloqueio):
            self.ensaio(r["aprovacao"],**opcoes)
        self.ensaio(r["aprovacao"],**opcoes)
        self.assertTrue(self.ensaio(r["aprovacao"],**opcoes)["repetido"])
        self.assertEqual(1,self.d.escritas)
        self.assertEqual(2,len(self.d.estado["plano"]["destino"]["componentes"]))
        self.assertEqual([],a.reconciliar(self.c,self.api,self.d.estado,None,simular=True,
                                         retomar=True)["plano"]["destino"]["alterar"])

    def test_interface_sem_aprovacao_ou_em_runner(self):
        args = ["atualizar.py","politica.json",".","--diario-de","destino","--adotar-pr","4",
                "--revisao",SHA,"--versao",VERSAO]
        for extra in (["--aplicar"],["--aprovar-adocao","f"*64],["--diagnostico-gh"],["--iniciar"],
                      ["--estado-github"],["--vigiar"],["--retomar"]):
            with patch.object(a.sys,"argv",args+extra),self.assertRaisesRegex(a.Bloqueio,"ADOCAO_LOCAL"):
                a.main()
        with patch.object(a.sys,"argv",args),patch.dict(os.environ,GITHUB_ACTIONS="true"),self.assertRaises(a.Bloqueio):
            a.main()
        original = Path.read_bytes
        def ler_politica(caminho):
            if caminho==Path("politica.json"):
                return a.serializar(self.c)
            return original(caminho)
        with patch.object(a.sys,"argv",args),patch.object(Path,"read_bytes",ler_politica), \
             patch.object(a,"Diario",return_value=self.d),patch.object(a,"Github",return_value=self.api), \
             patch("builtins.print") as saida:
            self.assertEqual(0,a.main())
            r=json.loads(saida.call_args.args[0])
            self.assertEqual(self.d.escritas,0)
            with patch.object(a.sys,"argv",args+["--aplicar","--aprovar-adocao",r["aprovacao"]]):
                self.assertEqual(0,a.main())
                self.assertEqual(self.d.escritas,1)

    def test_mutacao_unica_cas(self):
        d = object.__new__(a.Diario)
        d.api = a.Github({"estado":self.c["destino"]},diagnostico=True)
        d.sha,d.branch,d.leitura = ANTES,self.d.branch,True
        resposta = a.serializar(dict(data=dict(createCommitOnBranch=dict(commit=dict(oid=DEPOIS)))))
        d.ponta = Mock(side_effect=[ANTES,DEPOIS])
        d.conferir = Mock(return_value=b'{}\n')
        with patch.object(a.subprocess,"run",return_value=Mock(returncode=0,stdout=resposta)) as gh:
            d.adotar({})
            with self.assertRaisesRegex(a.Bloqueio,"DIAGNOSTICO"):
                d.api.commit("estado","main",ANTES,{"estado.json":b"{}"},"x")
            gh.assert_called_once()
            dados = json.loads(gh.call_args.kwargs["input"])["variables"]["input"]
            self.assertEqual(ANTES,dados["expectedHeadOid"])
            self.assertEqual(self.d.branch,dados["branch"]["branchName"])
            self.assertEqual(["estado.json"],[x["path"] for x in dados["fileChanges"]["additions"]])
