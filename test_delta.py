# GuinalzID/mirroring-from-free-to-paid · FT-046 · RCF.md
# SPDX-License-Identifier: MPL-2.0
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from workflows import mirror as m
from test_mirror import CFG, SHA, PAI, NOVO, ARVORE, SELECAO, arvore, revisao
from test_promocao import par


class Delta(unittest.TestCase):
    def test_cem_iguais_sem_escrita_ou_git(self):
        for politica in ["padrao", "volume", m.AMPLA]:
            cfg = dict(CFG, politica=politica, perfil="projeto")
            itens = {f"{i}.ts": str(i).encode() for i in range(100)}
            itens[m.CONFIG] = json.dumps(cfg).encode()
            origem, remoto = par()
            def api(path):
                if path.startswith("/git/trees/"):
                    return arvore(ARVORE, itens)
                if path.startswith("/git/commits/"):
                    return revisao(cfg, SHA)
                return remoto(path)
            self.assertEqual(m.publicar(origem, api, cfg, SHA, itens, self.fail), SHA)

    def criar(self, anterior, atual, adulterar=False):
        posts = []
        def api(path, corpo=None):
            if corpo:
                posts.append((path, corpo))
                if path == "/git/blobs":
                    return {"sha": m.objeto(m.base64.b64decode(corpo["content"]))}
                self.assertEqual(path, "/git/trees")
                return {"sha": NOVO}
            self.assertEqual(path, "/git/trees/"+NOVO+"?recursive=1")
            return arvore(NOVO, anterior if adulterar else atual)
        antes = {k:m.objeto(b) for k,b in anterior.items()}
        depois = {k:m.objeto(b) for k,b in atual.items()}
        plano = m.planejar(antes, depois, atual)
        m.criar_arvore(api, ARVORE, antes, depois, *plano)
        return posts

    def test_renomeacao_copia_exclusao_e_utf8(self):
        posts = self.criar({"a":b"A","b":b"B","c":b"C"},
                           {"a":b"A","d":b"B","e":b"A","f":"ação".encode()})
        [(rota, corpo)] = posts
        self.assertEqual(rota, "/git/trees")
        self.assertEqual(corpo["base_tree"], ARVORE)
        itens = {i["path"]:i for i in corpo["tree"]}
        self.assertEqual(set(itens), set("bcdef"))
        self.assertIsNone(itens["b"]["sha"])
        self.assertIsNone(itens["c"]["sha"])
        self.assertEqual(itens["d"]["sha"], m.objeto(b"B"))
        self.assertEqual(itens["e"]["sha"], m.objeto(b"A"))
        self.assertEqual(itens["f"]["content"], "ação")

    def test_lote_e_deduplicacao(self):
        for b in (b"\xff",b"novo",b"\0"):
            posts = self.criar({}, {str(i):b for i in range(100)})
            self.assertEqual([p for p,_ in posts], ["/git/blobs","/git/trees"])
            self.assertTrue(all(i["sha"] == m.objeto(b) for i in posts[1][1]["tree"]))
        self.assertFalse(m.usar_lote(dict(politica="volume"), {"a":b"x"}))
        self.assertTrue(m.usar_lote(dict(politica=m.AMPLA), {"a":b"x"*1000001}))

    def test_pasta_e_arquivo(self):
        for a,b in [("a","a/b"),("a/b","a")]:
            posts = self.criar({a:b"1","x":b"x"}, {b:b"1","x":b"x"})
            self.assertEqual(len(posts), 1)
            self.assertNotIn("base_tree", posts[0][1])
            self.assertTrue(all("sha" in i for i in posts[0][1]["tree"]))
        self.assertRaisesRegex(m.Recusa, "ARVORE_DIVERGENTE", self.criar, SELECAO, {"x":b"x"}, True)

    def test_git_filtrado_real(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=d).decode().strip()
            git("init","-q","-b","replica")
            git("config","uploadpack.allowFilter","true")
            Path(d,"a").write_bytes(b"antigo")
            Path(d,"b").write_bytes(b"remover")
            git("add","a","b")
            git("-c","user.name=CI","-c","user.email=ci@example.org","commit","-qm","inicio")
            git("switch","-qc","controle")
            alvo = {"p/a":b"antigo","c":b"novo","d":b"novo"}
            novo = m.via_git(Path(d).as_uri(), None, "replica", git("rev-parse","HEAD"), alvo, SHA, lambda:None)
            self.assertEqual(git("ls-tree","--name-only","-r",novo).splitlines(), sorted(alvo))
            self.assertEqual(git("show",novo+":p/a"),"antigo")


class Retomada(unittest.TestCase):
    def test_reenvio_so_em_reexecucao_e_sem_duplicar(self):
        cfg = dict(CFG, perfil="projeto", publicar=True)
        run = dict(id=8, head_branch="main", status="completed", conclusion="failure", display_title="publish-"+SHA)
        chamadas = []
        def api(path, body=None, method=None):
            if not path:
                return dict(id=2, full_name=cfg["destino"], default_branch="main", private=True)
            if "/runs?" in path:
                return dict(workflow_runs=([dict(run,id=9,status="queued")] if len(chamadas)>1 else [])+[run])
            self.assertEqual(body["inputs"]["revisao"], SHA)
            chamadas.append(path)
            raise TimeoutError()
        self.assertRaisesRegex(m.Recusa,"PUBLICACAO_FALHOU",m.disparar,api,cfg,SHA,Mock())
        self.assertFalse(chamadas)
        with patch.object(m.time, "sleep", side_effect=lambda _: chamadas.append("espera")):
            self.assertEqual(m.disparar(api,cfg,SHA,Mock(),retomar=True), 9)
        self.assertEqual(len(chamadas), 2)
        self.assertEqual(m.disparar(api,cfg,SHA,Mock(),retomar=True), 9)
        self.assertEqual(len(chamadas), 2)

    def test_despacho_nao_emite_recibo_falso(self):
        from contextlib import chdir
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            cfg = dict(CFG, aguardar=False)
            Path(m.CONFIG).parent.mkdir(parents=True)
            Path(m.CONFIG).write_text(json.dumps(cfg))
            origem, destino = par()
            Path("evento").write_text(json.dumps({"repository":origem("")}))
            env = dict(GITHUB_EVENT_NAME="push", GITHUB_EVENT_PATH="evento", GITHUB_SHA=SHA,
                       GITHUB_REPOSITORY_ID="1", GITHUB_REPOSITORY=cfg["origem"],
                       ORIGIN_TOKEN="local",MIRROR_TOKEN="local",GITHUB_OUTPUT="saida")
            original = destino.side_effect
            destino.side_effect = lambda p: {"build_type":"workflow"} if p=="/pages" else original(p)
            with patch.object(m,"canal",side_effect=[origem,destino]), patch.object(m,"verificar_push"), \
                 patch.object(m,"entrada_build",return_value={}), patch.object(m,"publicar",return_value=SHA), \
                 patch.object(m,"disparar",return_value=11), patch.object(m,"acompanhar") as espera:
                m.executar(env)
            espera.assert_not_called()
            self.assertIn("execucao=11\nverificado=false\nhook_concluido=false",Path("saida").read_text())

    def test_pages_assincrono_exige_https_e_ponta(self):
        from test_papeis import Papeis
        caso = Papeis()
        self.addCleanup(caso.doCleanups)
        caso.setUp()
        caso.env.update(GITHUB_OUTPUT="saida")
        caso.config["aguardar"] = False
        caso.executar()
        self.assertEqual(Path("saida").read_text(),"confirmar=true\n")
        caso.env["MIRROR_POS_DEPLOY"] = "true"
        def provar(*args, **kwargs):
            self.assertTrue(kwargs["por_oid"])
            self.assertEqual(args[2],m.objeto(b"teste"))
            caso.refs["gh-pages"] = NOVO
            return True
        original = caso.api
        caso.api = lambda p: dict(build_type="workflow",html_url="https://example.org") if p=="/pages" else original(p)
        with patch.object(m,"verificar_http",return_value=True) as verificar:
            caso.executar()
            verificar.side_effect = provar
            self.assertRaises(ValueError, caso.executar)

    def test_assincrono(self):
        for opcoes in (dict(aguardar=1),dict(aguardar=False,publicar=False),
                       dict(aguardar=False,espera_segundos=60,perfil="projeto",publicar=True)):
            self.assertRaises(ValueError,m.configuracao,json.dumps(CFG|opcoes).encode())
        self.assertFalse(m.configuracao(json.dumps(dict(CFG,aguardar=False)).encode())[0]["aguardar"])
        with patch.object(m,"build_opener") as abrir:
            r = abrir.return_value.open.return_value.__enter__.return_value
            r.status = 200
            r.read.side_effect = [SHA.encode(), b"ok", SHA.encode(), b"antigo"]
            for valido in (True, False):
                self.assertEqual(m.verificar_http("https://example.org",SHA,m.objeto(b"ok"),por_oid=True), valido)


class Rede(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(CFG, perfil="projeto",branch_destino="copia")
        self.src = dict(id=1,full_name=CFG["origem"],private=True,archived=False,disabled=False,
                        default_branch="main",fork=False)
        self.dst = dict(self.src,id=2,full_name=CFG["destino"],fork=True,source=self.src,parent=self.src,has_pages=False)
        self.atual = PAI
        self.escritas = []
        self.arquivos = {"app.py":b"2"}

    def origem(self,path):
        return self.src if not path else {"object":{"sha":SHA}}

    def destino(self,path,body=None,method=None):
        if not path:
            return self.dst
        if path.startswith("/git/ref/"):
            return {"object":{"sha":self.atual}}
        if path.startswith("/git/commits/"):
            sha = path.split("/")[-1]
            return {"sha":sha,"tree":{"sha":sha}}
        if path.startswith("/git/trees/"):
            sha = path.split("/")[-1].split("?")[0]
            return arvore(sha,self.arquivos if sha==SHA else {"app.py":b"1"})
        self.assertEqual((method,path,body),("PATCH","/git/refs/heads/copia",dict(sha=SHA,force=False)))
        self.escritas.append(path)
        self.atual = SHA
        return {"object":{"sha":SHA}}

    def test_avanco_e_repeticao_sem_objetos(self):
        for _ in range(2):
            self.assertEqual(m.integral(self.origem,self.destino,self.cfg,PAI,SHA), SHA)
        self.assertEqual(len(self.escritas), 1)

    def test_fora_da_rede_publicacao_e_corrida(self):
        for op in [dict(source={"id":42}),dict(private=False),dict(has_pages=True),dict(fork=False)]:
            with patch.dict(self.dst,op):
                self.assertRaises(ValueError,m.integral,self.origem,self.destino,self.cfg,PAI,SHA)
        for nomes in ({},{"app.py":b"", ".github/workflows/novo.yml":b""}):
            self.arquivos = nomes
            self.assertRaises(ValueError,m.integral,self.origem,self.destino,self.cfg,PAI,SHA)
        self.atual = NOVO
        self.assertRaisesRegex(m.Recusa,"PONTA_ALTERADA",m.integral,self.origem,self.destino,self.cfg,PAI,SHA)
        self.assertFalse(self.escritas)
