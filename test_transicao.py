# GuinalzID · FT-016 · RCF.md
# SPDX-License-Identifier: MPL-2.0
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


def pacote(files=FILES, link=False, *, extra=b"", incluir_dir=False, formato=tarfile.PAX_FORMAT):
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w", format=formato) as tf:
        if incluir_dir:
            for nome in (".","./p","./p/capa:b"):
                entry = tarfile.TarInfo(nome)
                entry.type = tarfile.DIRTYPE
                entry.mode = 0o755
                entry.mtime = 1700000000
                tf.addfile(entry)
        for n, b in files.items():
            i = tarfile.TarInfo("./"+n)
            i.size = len(b)
            if link:
                i.type = tarfile.SYMTYPE
                i.linkname = "../../fora"
            tf.addfile(i, io.BytesIO(b))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("artifact.tar", tar.getvalue()+extra)
    return buf.getvalue()


class Transicao(unittest.TestCase):
    def setUp(self):
        self.zip = pacote()
        self.art = dict(id=9, expired=False, name="github-pages", digest="sha256:"+t.hash256(self.zip),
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
        def criar(*args):
            self.refs.append(dict(name=t.RAMO, commit=dict(sha=REV)))
            return REV, REV
        with patch.object(t, "enviar_git", side_effect=criar) as envio, patch.object(t, "confirmar_reserva") as ver:
            t.reservar(self.dir, sha)
            self.assertRaises(ValueError, t.reservar, self.dir, sha)
            envio.assert_called_once()
            ver.assert_called_once_with(DST, REV, REV, sha)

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
                self.assertRaises(ValueError, t.tar_validado, pacote(FILES | {n:b"x"}))
        self.assertRaises(ValueError, t.tar_validado, pacote(link=True))
        self.assertRaises(ValueError, t.tar_validado, pacote({"a":b"x"}))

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

    def test_tar_original_exato(self):
        p, sha = self.capturar()
        tar = self.dir/"artifact.tar"
        original = t.tar_validado(self.zip)[1]
        with patch.object(t, "controle", return_value=(json.loads(p), FILES, original)), \
             patch.dict(t.os.environ, REVISAO=REV, GITHUB_RUN_ID="7", GITHUB_SHA=REV):
            self.refs.append(dict(name=t.RAMO, commit=dict(sha=REV)))
            t.preparar(tar)
            self.assertRaises(FileExistsError, t.preparar, tar)
            self.ds.append(dict(id=3,sha=REV,ref="main"))
            self.assertRaises(ValueError, t.preparar)
        self.assertEqual(tar.read_bytes(), original)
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
        with patch.object(t, "gh", side_effect=remoto), patch.dict(t.os.environ, env), \
             patch.object(t, "ler_git", return_value=(plano, self.zip)):
            self.assertEqual(t.controle()[1], FILES)
            for key, value in (("GITHUB_REPOSITORY_ID", "1"), ("GITHUB_REF", "refs/heads/dev"),
                               ("GITHUB_EVENT_NAME", "push"), ("GITHUB_SHA", "e"*40),
                               ("APROVACAO", "e"*64)):
                with patch.dict(t.os.environ, {key:value}):
                    self.assertRaises(ValueError, t.controle)

    @patch.dict(t.os.environ, GIT_CONFIG_COUNT="0")
    def test_git_exclusivo_e_resposta_perdida(self):
        import subprocess
        plano, aprovado = self.capturar()
        local = Path(self.temp.name)/"repositorio"
        subprocess.run(["git","init","-q","--bare",str(local)],check=True)
        normal = subprocess.run
        chamadas = []
        def perder_resposta(cmd, **kw):
            result = normal(cmd, **kw)
            if "push" in cmd:
                chamadas.append(cmd)
                raise subprocess.TimeoutExpired(cmd, 300)
            return result
        with patch.object(t.subprocess, "run", side_effect=perder_resposta):
            rev, tree = t.enviar_git(local.as_uri(), plano, self.zip, aprovado, lambda: None)
            self.assertRaisesRegex(ValueError, "RESERVA_OCUPADA", t.enviar_git,
                                   local.as_uri(), plano, self.zip, aprovado, lambda: None)
        self.assertEqual(len(chamadas),1)
        self.assertEqual(t.ler_git(local.as_uri(), rev), (plano, self.zip))
        self.assertRaisesRegex(ValueError, "RESERVA_DIVERGENTE", t.ler_git, local.as_uri(), "f"*40)
        def git(*args):
            return subprocess.check_output(["git",*args],cwd=local)
        self.assertEqual(git("rev-list","--parents","-1", t.RAMO).strip(), rev.encode())
        self.assertEqual(git("rev-parse",rev+"^{tree}").strip(),tree.encode())
        self.assertEqual(git("show",rev+":"+t.PLANO), plano)
        self.assertEqual(git("show",rev+":"+t.ZIP), self.zip)

    @patch.dict(t.os.environ, GIT_CONFIG_COUNT="0")
    def test_corrida_entre_leitura_e_envio(self):
        import subprocess
        plano, aprovado = self.capturar()
        local = Path(self.temp.name)/"concorrente"
        subprocess.run(["git","init","-q","-b","main",str(local)],check=True)
        normal = subprocess.run
        def competir(cmd, **kw):
            if "push" in cmd:
                normal(["git","-c","user.name=CI","-c","user.email=ci@example.org",
                        "commit","--allow-empty","-qm","concorrente"],cwd=local,check=True)
                normal(["git","branch",t.RAMO],cwd=local,check=True)
            return normal(cmd, **kw)
        with patch.object(t.subprocess, "run", side_effect=competir):
            self.assertRaisesRegex(ValueError, "RESERVA_DIVERGENTE", t.enviar_git,
                                   local.as_uri(), plano, self.zip, aprovado, lambda:None)
        self.assertEqual(subprocess.check_output(["git","log","-1","--format=%s",t.RAMO],
                                                 cwd=local).strip(), b"concorrente")

    def test_falha_leitura_bloqueia_aceite(self):
        _, aprovado = self.capturar()
        with patch.object(t, "gh", side_effect=[dict(object=dict(sha=REV)),dict(tree=dict(sha=REV))]), \
             patch.object(t, "carregar", side_effect=TimeoutError):
            self.assertRaises(TimeoutError, t.confirmar_reserva, DST, REV, REV, aprovado)

    def test_expiracao_sem_recriar_artefato(self):
        self.art["expired"] = True
        self.assertRaisesRegex(ValueError, "ARTEFATO_EXPIRADO", self.capturar)
        self.assertFalse(self.dir.exists())
        t.capturar(SRC, DST, 9, self.dir, cache=self.zip)
        self.assertEqual((self.dir/t.ZIP).read_bytes(), self.zip)
        self.assertFalse(self.ops)

    def test_diretorios_datas_e_bytes_originais(self):
        z = pacote(incluir_dir=True)
        with zipfile.ZipFile(io.BytesIO(z)) as ar:
            esperado = ar.read("artifact.tar")
        itens, original = t.tar_validado(z)
        self.assertEqual(original, esperado)
        self.assertEqual(itens, FILES)
        with tarfile.open(fileobj=io.BytesIO(original)) as tf:
            self.assertEqual(sum(m.isdir() and m.mtime == 1700000000 for m in tf), 3)
        self.assertRaisesRegex(ValueError, "TAR_FINAL", t.tar_validado, pacote(extra=b"x"*512))
        self.assertRaisesRegex(ValueError, "TAR_FINAL", t.tar_validado, pacote(extra=esperado))

    def test_gnu_caminho_longo_oculto_e_historico(self):
        caminho = "p/capa:b/"+"a"*122+"/index.html"
        self.assertGreater(len(caminho.encode()), 140)
        itens = FILES | {caminho:b"longo", ".manifesto-publico.json":b"{}"}
        zipado = pacote(itens, incluir_dir=True, formato=tarfile.GNU_FORMAT)
        fs, tar = t.tar_validado(zipado)
        self.assertEqual(itens, fs)
        self.assertEqual(tar, zipfile.ZipFile(io.BytesIO(zipado)).read("artifact.tar"))
        self.assertEqual(tar[257:265], b"ustar  "+bytes(1))
