# GuinalzID/mirroring-from-free-to-paid · FT-002 · RCF.md
# SPDX-License-Identifier: MPL-2.0
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from workflows import mirror as m
from workflows.mirror import pacote, publicar

SHA = "1"*40
CFG = dict(origem="O/P", origem_id=1, destino="D/O_P", destino_id=2)


PAI, NOVO, BASE, ARVORE = (c*40 for c in "2345")
SELECAO = {m.CONFIG: json.dumps(CFG).encode(), "index.html": b"teste"}


def arvore(sha, arquivos):
    return dict(sha=sha, truncated=False, tree=[
        dict(path=n, type="blob", mode="100644", sha=m.objeto(d)) for n, d in arquivos.items()])


def revisao(config=CFG, sha=PAI, gerenciada=True):
    return dict(sha=sha, tree={"sha": ARVORE if gerenciada else BASE},
                parents=[{"sha": "a"*40}] if gerenciada else [],
                message=m.mensagem(config, SHA, ARVORE, "a"*40) if gerenciada else "início")


def dados_git(path, body=None, repetir=False):
    if path == "/git/commits/" + PAI:
        return revisao(gerenciada=repetir)
    if path == "/git/trees/" + BASE + "?recursive=1":
        return arvore(BASE, {})
    if path == "/git/trees/" + ARVORE + "?recursive=1":
        return arvore(ARVORE, SELECAO)
    if path == "/git/blobs":
        return {"sha": m.objeto(m.base64.b64decode(body["content"]))}
    if path == "/git/trees":
        return {"sha": ARVORE}
    if path == "/git/commits":
        return dict(sha=NOVO, tree={"sha": body["tree"]}, message=body["message"],
                    parents=[{"sha": p} for p in body["parents"]])
    raise AssertionError(path)


class Teste(unittest.TestCase):
    def test_lista(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path/"site").mkdir()
            (path/"site/index.html").write_bytes(b"teste")
            (path/"site/privado").write_bytes(b"privado")
            for nome, valor in [("index.html", b"teste"), ("../x.html", b"x"),
                                (".git/config", b""), ("index.html", b"outro")]:
                manifesto = {"index.html": hashlib.sha256(b"teste").hexdigest(),
                             nome: hashlib.sha256(valor).hexdigest()}
                (path/"mirror.json").write_text(json.dumps(manifesto))
                if valor == b"teste":
                    self.assertEqual(pacote(path), {"index.html": b"teste", ".nojekyll": b""})
                else:
                    self.assertRaises(ValueError, pacote, path)

    def executar(self, alterado=False, publico=False, repetir=False, falha=False):
        chamadas, refs = [], iter([SHA, "2"*40 if alterado else SHA])
        def fonte(p):
            if p:
                return {"object": {"sha": next(refs)}}
            return dict(full_name="O/P", private=True, id=1, default_branch="main",fork=False, archived=False)
        def alvo(p, body=None, metodo=None):
            if not p:
                return dict(full_name="D/O_P", private=not publico, id=2, default_branch="main",fork=False, archived=False)
            if p.startswith("/git/ref/"):
                return {"object": {"sha": PAI}}
            if p == "/git/commits":
                self.assertEqual(body["parents"], [PAI])
            if p == "/git/trees" and falha:
                raise TimeoutError()
            if metodo == "PATCH":
                self.assertFalse(body["force"])
                chamadas.append(p)
                return {"object": {"sha":body["sha"]}}
            return dados_git(p, body, repetir)
        try:
            publicar(fonte, alvo, CFG, SHA, SELECAO)
        finally:
            self.assertEqual(len(chamadas), int(not any([alterado, publico, repetir, falha])))

    def test_envio(self): self.executar()
    def test_idempotencia(self): self.executar(repetir=True)
    def test_corrida(self): self.assertRaises(ValueError, self.executar, alterado=True)
    def test_privacidade(self): self.assertRaises(ValueError, self.executar, publico=True)
    def test_rede(self): self.assertRaises(TimeoutError, self.executar, falha=True)

class Recuperacao(unittest.TestCase):
    def test_reconciliar(self):
        for ponta in (PAI, NOVO, "terceiro"):
            refs = iter([PAI, PAI, ponta])
            def fonte(p):
                if p:
                    return {"object":{"sha":SHA}}
                return dict(full_name="O/P",private=True,id=1,default_branch="main",fork=False,archived=False)
            def alvo(p,body=None,metodo=None):
                if not p:
                    return dict(full_name="D/O_P",private=True,id=2,default_branch="main",fork=False,archived=False)
                if p.startswith("/git/ref/"):
                    return {"object":{"sha":next(refs)}}
                if metodo=="PATCH":
                    raise TimeoutError()
                return dados_git(p, body)
            def alternativo(*args):
                self.assertEqual(ponta, PAI)
                return "via-git"
            args=(fonte,alvo,CFG,SHA,SELECAO,alternativo)
            if ponta=="terceiro":
                self.assertRaises(ValueError,publicar,*args)
            else:
                self.assertEqual(publicar(*args),NOVO if ponta==NOVO else "via-git")

    def test_git_local(self):
        from workflows.mirror import via_git
        from subprocess import check_output
        with TemporaryDirectory() as tmp:
            def git(*args):
                return check_output(["git",*args],cwd=tmp).decode().strip()
            git("init","-q","-b","publicacao")
            git("-c","user.name=Teste","-c","user.email=teste@example.org","commit","-qm","inicio","--allow-empty")
            pai=git("rev-parse","HEAD")
            git("switch","-qc","outra")
            args=(tmp,None,"publicacao",pai,{"lib/a.txt":b"abc"},SHA,lambda:None)
            novo=via_git(*args)
            self.assertEqual(git("show","publicacao:lib/a.txt"),"abc")
            self.assertEqual(git("rev-parse","publicacao^"),pai)
            self.assertRaises(ValueError,via_git,*args)
            self.assertEqual(via_git(*args[:3],novo,*args[4:]),novo)
            segundo = via_git(tmp, None, "publicacao", novo, {"b.txt": b"dois"}, "2"*40, lambda:None)
            volta = via_git(*args[:3], segundo, *args[4:])
            self.assertEqual(git("rev-parse", volta+"^"), segundo)
            self.assertEqual(git("rev-parse", volta+"^{tree}"), git("rev-parse", novo+"^{tree}"))

    def test_artefato_generico(self):
        from workflows.mirror import branches
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path/"dist").mkdir()
            (path/"dist/dados.csv").write_bytes(b"a,b")
            (path/"mirror.json").write_text(json.dumps({"dados.csv": hashlib.sha256(b"a,b").hexdigest()}))
            self.assertEqual(pacote(path, "artefatos"), {"dados.csv": b"a,b"})
            self.assertRaises(ValueError, pacote, path)
            self.assertRaises(ValueError, branches, {"branch_origem":"dev","branch_destino":"espelho"})
            self.assertRaises(ValueError, branches, {"branch_destino":"../refs"})

class Publicacao(unittest.TestCase):
    def test_desligada(self):
        from workflows.mirror import disparar
        self.assertEqual(disparar(self.fail,dict(CFG,publicar=False),SHA,self.fail),"somente-replica")
        self.assertEqual(disparar(self.fail,dict(CFG,perfil="artefatos"),SHA,self.fail),"somente-replica")
        self.assertRaises(ValueError, disparar, self.fail, dict(CFG,publicar="false"),SHA,self.fail)
        self.assertRaises(ValueError, disparar, self.fail, dict(CFG,perfil="artefatos",publicar=True),SHA,self.fail)

    def test_disparo(self):
        from workflows.mirror import disparar
        def verificar(api):
            if api("/git/ref/heads/gh-pages")["object"]["sha"] != SHA:
                raise ValueError
        for modo in ("novo","repetido","incerto","superado"):
            chamadas=[]
            def alvo(path,corpo=None,metodo=None):
                if not path:
                    return dict(id=2,full_name="D/O_P",private=True,default_branch="main")
                if path=="/pages":
                    return {"build_type":"workflow"}
                if path.startswith("/git/ref/"):
                    return {"object":{"sha":"antigo" if modo=="superado" else SHA}}
                if "/runs?" in path:
                    runs=[dict(id=17,head_branch="main",display_title="publish-"+SHA,status="queued")] if modo=="repetido" or chamadas else []
                    return {"workflow_runs":runs}
                self.assertEqual(path,"/actions/workflows/guinalzid-mirroring-from-free-to-paid-publish.yml/dispatches")
                self.assertEqual(corpo["inputs"],dict(revisao=SHA,branch="gh-pages"))
                chamadas.append(corpo)
                if modo=="incerto":
                    raise TimeoutError()
                return {}
            if modo=="superado":
                self.assertRaises(ValueError,disparar,alvo,CFG,SHA,lambda: verificar(alvo))
            else:
                self.assertEqual(disparar(alvo,CFG,SHA,lambda: verificar(alvo)),17)
            self.assertEqual(len(chamadas),int(modo in ("novo","incerto")))

class Destino(unittest.TestCase):
    def test_padrao(self):
        from workflows.mirror import resolver_destino
        for nome in (None, "", " "):
            for papel in ("admin", "maintain", "write", "read", "triage", "custom"):
                def conferir(path):
                    self.assertEqual(path, "/collaborators/jeanCarloEM/permission")
                    return dict(user=dict(login="JeanCarloEM"), role_name=papel, permission="write")
                config = dict(CFG, destino=nome)
                if papel in ("admin", "maintain"):
                    self.assertEqual(resolver_destino(conferir, config)["destino"], "Publicados/O_P")
                else:
                    self.assertRaises(ValueError, resolver_destino, conferir, config)

    def test_explicito(self):
        from workflows.mirror import resolver_destino
        self.assertEqual(resolver_destino(self.fail, CFG), CFG)
        for v in (True, 0, -1, 1, "2"):
            self.assertRaises(ValueError, resolver_destino, self.fail, dict(CFG, destino_id=v))

    def test_inconclusivo(self):
        from workflows.mirror import resolver_destino
        dados = dict(origem="O/P", origem_id=1, destino_id=2)
        self.assertRaises(ValueError, resolver_destino,
                          lambda _: dict(user=dict(login="outro"), role_name="admin"), dados)
        def sem_permissao(_):
            raise PermissionError()
        self.assertRaises(PermissionError, resolver_destino, sem_permissao, dados)

class Origem(unittest.TestCase):
    def test_operadores(self):
        from workflows.mirror import verificar_push
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name)/"push.json"
        path.write_text(json.dumps(dict(repository=dict(default_branch="main", private=True, full_name="O/P", id=1),
                                        ref="refs/heads/main", deleted=False, forced=False, after=SHA)))
        env = dict(MIRROR_BRANCH_ORIGEM="main", GITHUB_EVENT_PATH=str(path), GITHUB_SHA=SHA, GITHUB_REF="refs/heads/main", GITHUB_REPOSITORY="O/P",
                   GITHUB_EVENT_NAME="push", GITHUB_REF_PROTECTED="false",
                   GITHUB_ACTOR_ID="15", GITHUB_ACTOR="op", GITHUB_TRIGGERING_ACTOR="op")
        self.assertRaises(ValueError, verificar_push, env, CFG)
        verificar_push(dict(env, GITHUB_REF_PROTECTED="true"), CFG)
        env["MIRROR_OPERATORS"] = "23,15"
        verificar_push(env, CFG)
        for k, valor in (("GITHUB_TRIGGERING_ACTOR","outra"), ("GITHUB_ACTOR_ID","5"),
                         ("GITHUB_REF","refs/heads/dev"), ("MIRROR_OPERATORS","15,"),
                         ("GITHUB_EVENT_NAME","pull_request")):
            self.assertRaises(ValueError, verificar_push, dict(env, **{k: valor}), CFG)
