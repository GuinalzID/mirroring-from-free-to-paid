# GuinalzID · FT-016 · RCF.md
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import zipfile

from workflows import transicao as t

SRC, DST = "Equipe/Aplicacao", "Publicados/Equipe_Aplicacao"
REV = "d"*40
URL = "https://publicados.github.io/Equipe_Aplicacao/"
FILES = {"index.html": b"antigo", "p/capa:b/index.html": b"historico", "CNAME": b"www.site.example\n"}


def pacote(files=FILES, link=False):
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as tf:
        for n, b in files.items():
            i = tarfile.TarInfo("./"+n)
            i.size = len(b)
            if link:
                i.type = tarfile.SYMTYPE
                i.linkname = "../../fora"
            tf.addfile(i, io.BytesIO(b))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("artifact.tar", tar.getvalue())
    return buf.getvalue()


class Transicao(unittest.TestCase):
    def setUp(self):
        self.zip = pacote()
        self.art = dict(id=9, name="github-pages", digest="sha256:"+t.hash256(self.zip),
                        size_in_bytes=len(self.zip), workflow_run=dict(id=7, repository_id=1,
                        head_repository_id=1, head_branch="main", head_sha=REV))
        self.run = dict(id=7, repository=dict(id=1), conclusion="success", head_branch="main",
                        head_sha=REV, event="push")
        self.refs = [dict(name="main", commit=dict(sha=REV))]
        self.ds = []
        self.ops = []
        self.site = {}
        self.status = "success"
        self.principal = []
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)/"backup"
        for name, func in (("gh", self.api), ("obter", self.web)):
            p = patch.object(t, name, side_effect=func)
            p.start()
            self.addCleanup(p.stop)

    def web(self, url, size):
        if url.startswith("https://www.site.example/"):
            return FILES[url.split("/", 3)[-1] or "index.html"]
        if url in self.site:
            return self.site[url]
        raise HTTPError(url, 404, "ausente", {}, None)

    def api(self, r, path, *, binario=False, corpo=None):
        if corpo is not None:
            self.assertEqual(r, DST)
            self.ops.append(path)
            if path == "/git/blobs":
                import base64, hashlib
                b = base64.b64decode(corpo["content"])
                return dict(sha=hashlib.sha1(f"blob {len(b)}\0".encode()+b, usedforsecurity=False).hexdigest())
            if path == "/git/trees":
                return dict(sha=REV)
            if path == "/git/commits":
                return dict(sha=REV, tree=dict(sha=REV), parents=[])
            if path == "/git/refs":
                self.refs.append(dict(name=t.RAMO, commit=dict(sha=REV)))
                return dict(object=dict(sha=REV))
        if path == "/":
            return dict(id=1 if r == SRC else 2, full_name=r, private=r == DST, fork=False,
                        archived=False, default_branch="main", has_pages=True)
        if path == "/git/ref/heads/main":
            return dict(object=dict(sha=REV))
        if path == "/pages":
            return dict(public=True, build_type="workflow", cname="www.site.example" if r == SRC else None,
                        html_url=URL)
        if path.startswith("/deployments?"):
            return [dict(id=3, environment="github-pages", sha=REV)] if r == SRC else self.ds
        if path.startswith("/deployments/"):
            return dict(state=self.status, log_url=f"https://github.com/{r}/actions/runs/7/job/2"),
        if path == "/actions/artifacts/9":
            return self.art
        if path == "/actions/artifacts/9/zip":
            return self.zip
        if path == "/actions/runs/7":
            return self.run if r == SRC else dict(path="dynamic/pages/pages-build-deployment")
        if path.startswith("/branches?"):
            return self.refs
        if path.startswith("/git/commits/"):
            return dict(sha=path.split("/")[-1], parents=[], tree=dict(sha="b"*40))
        if path.startswith("/git/trees/"):
            return dict(truncated=False, tree=self.principal if REV in path else
                        [dict(path=".nojekyll", type="blob", mode="100644", size=0)])
        if path.startswith("/contents/"):
            return dict(type="file")
        self.fail(path)

    def capturar(self):
        t.capturar(SRC, DST, 9, self.dir)
        p = (self.dir/t.PLANO).read_bytes()
        return p, t.hash256(p)

    def test_captura_e_reserva_unica(self):
        p, sha = self.capturar()
        self.assertEqual(self.ops, [])
        self.assertEqual(t.validar(p, self.zip, sha)[1], FILES)
        self.assertRaises(FileExistsError, self.capturar)
        self.assertRaises(ValueError, t.reservar, self.dir, "0"*64)
        self.assertEqual(self.ops, [])
        t.reservar(self.dir, sha)
        self.assertEqual(self.ops, ["/git/blobs"]*2+["/git/trees", "/git/commits", "/git/refs"])
        self.assertRaises(ValueError, t.reservar, self.dir, sha)
        self.assertEqual(self.ops.count("/git/refs"), 1)

    def test_recusa_origem_artefato_e_inventario(self):
        for obj, key, val in [(self.art, "name", "privado"), (self.art, "digest", "sha256:"+"a"*64),
                              (self.run, "head_sha", "0"*40), (self.run, "event", "pull_request"),
                              (self.art["workflow_run"], "head_repository_id", 3)]:
            with self.subTest(key=key), patch.dict(obj, {key:val}):
                self.assertRaises(ValueError, self.capturar)
                self.assertFalse(self.dir.exists())
        p, sha = self.capturar()
        info = json.loads(p)
        info["arquivos"].pop("index.html")
        alterado = t.serializar(info)
        self.assertRaises(ValueError, t.validar, alterado, self.zip, t.hash256(alterado))
        self.assertRaises(ValueError, t.validar, p, self.zip+b"x", sha)
        self.run["head_sha"] = "b"*40
        self.assertRaises(ValueError, t.reservar, self.dir, sha)
        self.assertFalse(self.ops)

    def test_bloqueia_ocupacao_e_reuso(self):
        self.principal.append(dict(type="blob", mode="100644", path="produto.ts"))
        self.assertRaises(ValueError, t.destino, DST)
        self.principal.clear()
        self.refs.append(dict(name="gh-pages", commit=dict(sha="a"*40)))
        self.ds.append(dict(id=1, sha="a"*40, ref="gh-pages"))
        self.assertEqual(t.destino(DST)["previa"], URL)
        self.ds.append(dict(id=2, sha=REV, ref="main"))
        self.assertRaises(ValueError, t.destino, DST)
        self.status = "inactive"
        self.assertRaises(ValueError, t.destino, DST)
        self.ds.clear()
        self.site[URL] = b"ocupado"
        self.assertRaises(ValueError, t.destino, DST)
        self.assertFalse(self.ops)

    def test_isolamento_do_tar(self):
        for n in ("../a", "a/.git/config", "a/.github/x", "Index.html", "index.html/sub",
                  "destino.json", ".env.local", "p%2Fa", "p\\x", "/absoluto", "mirror.json"):
            with self.subTest(n=n):
                self.assertRaises(ValueError, t.arquivo, pacote(FILES | {n:b"x"}))
        self.assertRaises(ValueError, t.arquivo, pacote(link=True))
        self.assertRaises(ValueError, t.arquivo, pacote({"a":b"x"}))

    def test_recuperacao_sem_republicar(self):
        p, sha = self.capturar()
        info = json.loads(p)
        self.site[URL] = b"diverge"
        self.assertRaises(ValueError, t.confirmar, info)
        self.site[URL] = self.site[URL+"index.html"] = FILES["index.html"]
        t.confirmar(info)
        for url in (URL, info["url"], "http://terceiro/"):
            self.assertRaises(ValueError, t.contingencia, info, url, ["CNAME"])
        for n in ("", "index.html", "CNAME"):
            self.site["https://terceiro/"+n] = FILES[n or "index.html"]
        t.contingencia(info, "https://terceiro/", ["CNAME"])
        self.assertFalse(self.ops)

    def test_tar_reconstruido_exato(self):
        p, sha = self.capturar()
        tar = self.dir/"artifact.tar"
        with patch.object(t, "controle", return_value=(json.loads(p), FILES)), \
             patch.dict(t.os.environ, REVISAO=REV, GITHUB_RUN_ID="7", GITHUB_SHA=REV):
            self.refs.append(dict(name=t.RAMO, commit=dict(sha=REV)))
            t.preparar(tar)
            self.assertRaises(FileExistsError, t.preparar, tar)
            self.ds.append(dict(id=3,sha=REV,ref="main"))
            self.assertRaises(ValueError, t.preparar)
        with tarfile.open(tar) as ar:
            self.assertEqual({i.name[2:]:ar.extractfile(i).read() for i in ar}, FILES)

    def test_controle_da_reserva_remota(self):
        plano, aprovado = self.capturar()
        def remoto(r, path, **kw):
            if path == "/git/commits/"+REV:
                return dict(sha=REV, parents=[], message="Pages bootstrap "+aprovado, tree=dict(sha=REV))
            if path.startswith("/git/trees"):
                return dict(truncated=False, tree=[dict(path=n, type="blob", mode="100644", size=1)
                                                   for n in (t.ZIP, t.PLANO)])
            if path.startswith("/contents/"):
                return plano if t.PLANO in path else self.zip
            return self.api(r, path, **kw)
        env = dict(GITHUB_REPOSITORY=DST, GITHUB_REPOSITORY_ID="2", GITHUB_EVENT_NAME="workflow_dispatch",
                   GITHUB_REF="refs/heads/main", GITHUB_SHA=REV, APROVACAO=aprovado, REVISAO=REV,
                   GITHUB_WORKFLOW_REF=DST+"/.github/workflows/"+t.FLUXO+"@refs/heads/main")
        with patch.object(t, "gh", side_effect=remoto), patch.dict(t.os.environ, env):
            self.assertEqual(t.controle()[1], FILES)
            for key, value in (("GITHUB_REPOSITORY_ID", "1"), ("GITHUB_REF", "refs/heads/dev"),
                               ("GITHUB_EVENT_NAME", "push"), ("GITHUB_SHA", "e"*40),
                               ("APROVACAO", "e"*64)):
                with patch.dict(t.os.environ, {key:value}):
                    self.assertRaises(ValueError, t.controle)

    def test_resposta_perdida_preserva_reserva(self):
        plano, aprovado = self.capturar()
        def falhar(r, path, **kw):
            resp = self.api(r, path, **kw)
            if path == "/git/refs":
                raise TimeoutError
            return resp
        with patch.object(t, "gh", side_effect=falhar):
            self.assertRaises(TimeoutError, t.reservar, self.dir, aprovado)
        self.assertRaises(ValueError, t.reservar, self.dir, aprovado)
        self.assertEqual(self.ops.count("/git/refs"), 1)
        self.assertEqual((self.dir/t.PLANO).read_bytes(), plano)
        self.assertEqual((self.dir/t.ZIP).read_bytes(), self.zip)
