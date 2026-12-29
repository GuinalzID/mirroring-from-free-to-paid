# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""O projeto decide a linguagem. O transporte não executa o conteúdo."""
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import zipfile

from workflows import mirror as m
from test_mirror import CFG, SHA


class Projeto(unittest.TestCase):
    def test_fontes_e_descritores_zip_e_disco(self):
        arquivos = {"src/app.tsx": b"export default 42", "lib/v1.0/main.py": b"raise RuntimeError",
                    "Makefile": b"all:", "src/run.sh": b"exit 1", "package.json": b"{}",
                    "config.yaml": b"enabled: true", "include/hello.c++": b"int main(){}",
                    ".config/exemplo.toml": b"[app]", "styles/main.scss": b"$a: 42;"}
        with TemporaryDirectory() as tmp, patch.object(m.subprocess, "run", side_effect=AssertionError):
            raiz = Path(tmp)
            manifesto = {k: hashlib.sha256(v).hexdigest() for k, v in arquivos.items()}
            (raiz/"mirror.json").write_text(json.dumps(manifesto))
            for nome, dados in arquivos.items():
                p = raiz/"projeto"/nome
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(dados)
            self.assertEqual(m.pacote(raiz, "projeto"), arquivos)
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as z:
                for p in raiz.rglob("*"):
                    if p.is_file():
                        z.write(p, p.relative_to(raiz).as_posix())
            with zipfile.ZipFile(buffer) as z:
                self.assertEqual(m.pacote(None, "projeto", "volume", z), arquivos)
                self.assertRaises(ValueError, m.pacote, None, "pages", "volume", z)

    def test_isolamento(self):
        for nome in (".git/config", ".github/workflows/a.yml", ".env.local", ".ssh/id_rsa",
                     "dir/.Git/HEAD", "../fora", "C:fora", ".npmrc", "a/.gitmodules"):
            with self.subTest(nome=nome):
                self.assertRaises(m.Recusa, m.validar_caminho, nome, "projeto", "padrao", None, {}, {})
        self.assertRaises(m.Recusa, m.branches, {"perfil": "projeto", "branch_destino": "gh-pages"})
        self.assertFalse(m.habilitada({"perfil": "projeto"}))
        self.assertRaises(ValueError, m.habilitada, {"perfil": "projeto", "publicar": 1})

    def test_despacho_sem_pages(self):
        config = dict(CFG, perfil="projeto", publicar=True)
        conferir = Mock()
        caminho = "/actions/workflows/guinalzid-mirroring-from-free-to-paid-publish-project.yml"
        chamadas = []

        def destino(path, corpo=None, metodo=None):
            chamadas.append(path)
            if not path:
                return dict(private=True, id=2, full_name=CFG["destino"], default_branch="main")
            if path.startswith(caminho + "/runs?"):
                return {"workflow_runs": []}
            if path == caminho + "/dispatches":
                self.assertEqual(corpo, dict(ref="main", inputs=dict(revisao=SHA, branch="mirror-project")))
                return dict(workflow_run_id=10)
            if path == "/actions/runs/10":
                return dict(id=10, path=".github/workflows/guinalzid-mirroring-from-free-to-paid-publish-project.yml", event="workflow_dispatch",
                            display_title="publish-"+SHA, status="completed", conclusion="success")
            self.fail(path)

        run = m.disparar(destino, config, SHA, conferir)
        m.acompanhar(destino, run, SHA, None, conferir, projeto=True)
        self.assertEqual(conferir.call_count, 2)
        self.assertNotIn("/pages", chamadas)
        self.assertRaises(ValueError, m.acompanhar, destino, run, SHA, b"", self.fail)

    def test_politica_exclusiva_e_caminhos(self):
        self.assertEqual(m.limites("projeto", m.AMPLA), (3000, 16_000_000, 256_000_000))
        for perfil in ("pages", "artefatos"):
            self.assertRaises(ValueError, m.limites, perfil, m.AMPLA)
        def validar(n, vistos=None, politica=m.AMPLA):
            m.validar_caminho(n, "projeto", politica, None, {}, {} if vistos is None else vistos)
        validar("mirror-auxiliar/github/build-impact.yml")
        validar("março/edição.ts")
        self.assertRaises(m.Recusa, validar, "edição.ts", {}, "volume")
        for n in ("a\u0303.ts", "a\u202e.js", "ﬁ.ts", "NUL.txt", "a/"+"ç"*128,
                  ".git/config", ".github/workflows/a.yml", "d/.ENV", "abc/../x", "x/id_rsa"):
            with self.subTest(n=n):
                self.assertRaises(m.Recusa, validar, n)
        for a,b in (("Straße/a", "STRASSE/b"), ("Ação", "ação/b"), ("Å.ts", "å.ts")):
            vistos = {}
            validar(a, vistos)
            self.assertRaises(m.Recusa, validar, b, vistos)

    def test_limites_zip_manifesto_digest(self):
        def promover(arquivos, alterar=False, sufixo=b""):
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("mirror.json", json.dumps({n:hashlib.sha256(d).hexdigest() for n,d in arquivos.items()}))
                for nome,dados in arquivos.items():
                    z.writestr("projeto/"+nome, dados)
            blob = stream.getvalue()+sufixo
            digest = hashlib.sha256(blob).hexdigest()
            env = dict(GITHUB_SHA=SHA, GITHUB_RUN_ID="9", MIRROR_ARTIFACT="42", MIRROR_DIGEST=digest)
            run = dict(id=9, repository_id=1, head_repository_id=1, head_sha=SHA, head_branch="main")
            meta = dict(workflow_run=run, id=42, expired=False, size_in_bytes=len(blob), digest="sha256:"+digest)
            cfg = dict(CFG, perfil="projeto", politica=m.AMPLA)
            return m.validar_build(meta, env, cfg, lambda _: b"x"+blob[1:] if alterar else blob)
        arquivos = {f"componentes/versão-{i:04}/app.ts": b"" for i in range(3000)}
        self.assertEqual(promover(arquivos), arquivos)
        self.assertRaises(ValueError, promover, arquivos | {"excesso": b""})
        self.assertRaises(ValueError, promover, {"x":b"abc"}, True)
        self.assertRaises(m.Recusa, promover, {"x":b"abc"}, False, b"extra")
        self.assertRaises(m.Recusa, promover, {"x":b"github_pat_"+b"x"*40})
        self.assertEqual(len(promover({"x": bytes(16_000_000)})["x"]), 16_000_000)
        self.assertRaises(m.Recusa, promover, {"x": bytes(16_000_001)})
        with patch.dict(m.LIMITES, {m.AMPLA: (5, 4, 6)}):
            self.assertEqual(len(promover({"a":b"1234","b":b"56"})), 2)
            self.assertRaises(m.Recusa, promover, {"a":b"1234","b":b"567"})

    def test_lote_real_sem_avanco_parcial(self):
        import subprocess
        cfg = dict(CFG, perfil="projeto", politica=m.AMPLA, publicar=True)
        with TemporaryDirectory() as tmp:
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=tmp).decode().strip()
            git("init", "-qb", "mirror-project")
            git("-c","user.name=CI","-c","user.email=test@example.org","commit","-qm","base","--allow-empty")
            base = git("rev-parse","HEAD")
            git("switch","-qc","main")
            def enviar(pai, arquivos, verificar=lambda:None):
                return m.via_git(Path(tmp).as_uri(), None, "mirror-project", pai, arquivos, SHA, verificar, config=cfg)
            a = {m.CONFIG:json.dumps(cfg).encode(), "ação.ts":b"const teste: number = 2"}
            b = a | {"ação.ts":b"const teste: number = 4"}
            inicial = enviar(base,a)
            self.assertEqual(git("rev-parse",inicial+":ação.ts"), m.objeto(a["ação.ts"]))
            self.assertEqual(git("rev-parse",inicial+":"+m.CONFIG), m.objeto(a[m.CONFIG]))
            self.assertEqual(enviar(inicial,a), inicial)
            self.assertRaises(TimeoutError, enviar, inicial, b, Mock(side_effect=TimeoutError))
            self.assertEqual(git("rev-parse","mirror-project"), inicial)
            segunda = enviar(inicial,b)
            volta = enviar(segunda,a)
            self.assertEqual(git("rev-parse",volta+"^"), segunda)
            self.assertEqual(git("rev-parse",volta+"^{tree}"),git("rev-parse",inicial+"^{tree}"))
