# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md · licença pendente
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
