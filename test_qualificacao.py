# GuinalzID/mirroring-from-free-to-paid · FT-055 · qualificação recuperada da FT-002
# SPDX-License-Identifier: MPL-2.0
"""Casos complementares de transporte e entrada, sem credenciais ou serviços reais."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from zipfile import ZipFile

from test_mirror import CFG, NOVO, PAI, SELECAO, SHA
from test_promocao import build, par
from workflows import mirror as m


class Entrada(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.site = self.raiz / "site"
        self.site.mkdir()
        self.lista = self.raiz / "mirror.json"

    def gravar(self, arquivos, pasta="site"):
        manifesto = {}
        for nome, dados in arquivos.items():
            arquivo = self.raiz / pasta / nome
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_bytes(dados)
            manifesto[nome] = hashlib.sha256(dados).hexdigest()
        self.lista.write_text(json.dumps(manifesto), encoding="utf-8")

    def test_limite_exato_de_arquivos(self):
        itens = {"index.html": b"piloto"} | {f"{i}.txt": b"x" for i in range(99)}
        self.gravar(itens)
        self.assertEqual(m.pacote(self.raiz), itens | {".nojekyll": b""})
        self.gravar(itens | {"extra.txt": b"x"})
        self.assertRaises(ValueError, m.pacote, self.raiz)

    def test_limites_exatos_por_arquivo_e_por_pacote(self):
        bloco = b"x" * 1_000_000
        itens = {f"{i}.bin": bloco for i in range(10)}
        self.gravar(itens, "dist")
        self.assertEqual(m.pacote(self.raiz, "artefatos"), itens)
        for excesso in (itens | {"extra.bin": b"x"}, {"0.bin": bloco + b"x"}):
            self.gravar(excesso, "dist")
            self.assertRaisesRegex(m.Recusa, "ARQUIVO", m.pacote, self.raiz, "artefatos")

    def test_manifesto_ambiguo_ou_invalido(self):
        self.gravar({"index.html": b"piloto"})
        par = self.lista.read_text(encoding="utf-8")[1:-1]
        for duplicada in (par, par.replace("index.html", "INDEX.html")):
            self.lista.write_text("{" + par + "," + duplicada + "}", encoding="utf-8")
            self.assertRaises(ValueError, m.pacote, self.raiz)
        for dados in (None, [], {}, {"index.html": None}, {"index.html": 42}):
            self.lista.write_text(json.dumps(dados), encoding="utf-8")
            self.assertRaises(ValueError, m.pacote, self.raiz)

    def test_nomes_recusados_antes_de_ler_o_conteudo(self):
        for nome in ("CNAME", ".env", ".github/workflows/push.yml", "x.js.map", "../x.txt",
                     r"sub\a.txt", "a/.git/config", "a//b.png", "/x.txt", "b.php", "x:alt.txt"):
            with self.subTest(nome=nome):
                self.assertRaises(m.Recusa, m.validar_caminho, nome, "pages", "padrao", None, {}, {})

    def test_erro_da_cli_nao_expoe_a_configuracao(self):
        evento = self.raiz / "push.json"
        evento.write_bytes(b"{}")
        cfg = self.raiz / m.CONFIG
        cfg.parent.mkdir(parents=True)
        cfg.write_bytes(b'{"privado":"marcador-reservado","privado":"outro"}')
        env = {k: os.environ[k] for k in ("SystemRoot", "TEMP", "TMP") if k in os.environ}
        env.update(GITHUB_EVENT_NAME="push", GITHUB_EVENT_PATH=str(evento))
        proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(Path(m.__file__).resolve())],
                              cwd=self.raiz, env=env, capture_output=True, timeout=15)
        self.assertEqual(proc.returncode, 1)
        self.assertIn(b"(ValueError)", proc.stderr)
        for texto in (b"privado", b"marcador-reservado", b"Traceback"):
            self.assertNotIn(texto, proc.stdout + proc.stderr)

    def test_vinculos_do_manifesto_do_arquivo_e_da_pasta(self):
        self.gravar({"index.html": b"piloto"})
        for alvo in (self.lista, self.site / "index.html"):
            with self.subTest(alvo=alvo.name):
                outro = self.raiz / "outro"
                os.link(alvo, outro)
                try:
                    self.assertRaisesRegex(m.Recusa, "ARQUIVO", m.pacote, self.raiz)
                finally:
                    outro.unlink()
        for tipo in ("is_symlink", "is_junction"):
            with patch.object(Path, tipo, lambda p: p == self.site):
                self.assertRaisesRegex(m.Recusa, "LINK", m.pacote, self.raiz)

    def test_indice_em_branco_somente_no_pages(self):
        for dados in (b"", b" \n\t"):
            itens = {"index.html": dados}
            self.gravar(itens)
            self.assertRaisesRegex(m.Recusa, "INDICE_VAZIO", m.pacote, self.raiz)
            with ZipFile(io.BytesIO(build(itens))) as z:
                self.assertRaisesRegex(m.Recusa, "INDICE_VAZIO", m.pacote, None, zip_build=z)
            for perfil, pasta in (("artefatos", "dist"), ("projeto", "projeto")):
                self.gravar(itens, pasta)
                self.assertEqual(m.pacote(self.raiz, perfil), itens)


class Rede(unittest.TestCase):
    @patch.object(m, "build_opener")
    def test_sessoes_separadas_e_sem_redirecionamento(self, construir):
        abrir = construir.return_value.open
        resposta = abrir.return_value.__enter__.return_value
        resposta.status = 200
        resposta.read.return_value = b'{"ok":true}'
        origem = m.canal("O/P", "fonte")
        destino = m.canal("D/O_P", "alvo")
        self.assertTrue(origem("/git/ref/heads/main")["ok"])
        resposta.status = 204
        self.assertEqual(destino("/dispatches", {}, "POST"), {})
        resposta.read.assert_called_once()
        for evento, caminho, chave, metodo in zip(
                abrir.call_args_list, ("O/P/git/ref/heads/main", "D/O_P/dispatches"),
                ("fonte", "alvo"), ("GET", "POST"), strict=True):
            req = evento.args[0]
            self.assertEqual(req.full_url, "https://api.github.com/repos/" + caminho)
            self.assertEqual(req.get_method(), metodo)
            self.assertEqual(req.get_header("Authorization"), "Bearer " + chave)
            self.assertEqual(evento.kwargs["timeout"], 20)
        for abertura in construir.call_args_list:
            self.assertIsNone(abertura.args[0].redirect_request())

    @patch.object(m, "build_opener")
    def test_repositorio_ambiguo_antes_da_sessao(self, construir):
        for repo in ("../P", "O/..", "./P", "O/.", "O/P?x", "O/P/extra", "O/P#x"):
            with self.subTest(repo=repo):
                self.assertRaises(ValueError, m.canal, repo, "teste")
        construir.assert_not_called()

    @patch.object(m, "build_opener")
    def test_resposta_duplicada_ou_truncada(self, construir):
        resp = construir.return_value.open.return_value.__enter__.return_value
        resp.status = 200
        api = m.canal("O/P", "teste")
        resp.read.return_value = b'{"object":{"sha":"1","sha":"2"}}'
        self.assertRaises(ValueError, api, "/git/ref/heads/main")
        for caminho, limite in (("", 3_000_000), ("/git/trees/abc?recursive=1", 12_000_000)):
            # Um prefixo JSON completo não comprova que o servidor terminou a resposta.
            dados = b"{}".ljust(limite)
            resp.read.side_effect = lambda n: dados[:n]
            self.assertEqual(api(caminho), {})
            dados += b" "
            self.assertRaises(ValueError, api, caminho)

    @patch.object(m.time, "sleep")
    def test_leitura_transitoria_limitada(self, pausa):
        for erro in (URLError(TimeoutError()), IncompleteRead(b""), HTTPError("", 503, "", {}, None)):
            if isinstance(erro, HTTPError):
                self.addCleanup(erro.close)
            api = Mock(side_effect=[erro, erro, {"ok": True}])
            self.assertEqual(m.ler(api, ""), {"ok": True})
            self.assertEqual(api.call_args_list, [call("")] * 3)
        inoperante = Mock(side_effect=TimeoutError())
        self.assertRaises(TimeoutError, m.ler, inoperante, "")
        self.assertEqual(inoperante.call_count, 3)
        self.assertEqual(pausa.call_args_list, [call(1), call(2)] * 4)

    @patch.object(m.time, "sleep")
    def test_recusa_nao_repetida(self, pausa):
        for status in (301, 401, 403, 404, 409, 422, 429):
            erro = HTTPError("", status, "", {}, None)
            self.addCleanup(erro.close)
            api = Mock(side_effect=erro)
            self.assertRaises(HTTPError, m.ler, api, "")
            api.assert_called_once_with("")
        pausa.assert_not_called()


class Recuperacao(unittest.TestCase):
    def test_git_push_inconclusivo(self):
        url = "https://github.com/D/O_P.git"
        for ponta in (NOVO, PAI, "f"*40):
            consultas = iter((PAI, ponta))
            def git(args, **kw):
                self.assertNotIn("sintetico", str(args))
                self.assertNotIn("GITHUB_TOKEN", kw["env"])
                self.assertIn("http.followRedirects=false", args)
                acao = args[3]
                if acao == "push":
                    self.assertEqual(args[4:], [url, NOVO + ":refs/heads/copia"])
                    raise subprocess.TimeoutExpired("git", 45)
                valores = {"rev-parse": PAI, "commit-tree": NOVO, "write-tree": "c"*40,
                           "hash-object": m.objeto(b"x")}
                valor = next(consultas) + "\trefs/heads/copia" if acao == "ls-remote" else valores.get(acao, "")
                return subprocess.CompletedProcess(args, 0, valor.encode())
            with self.subTest(ponta=ponta), patch.dict(os.environ, GITHUB_TOKEN="origem"), \
                 patch.object(m.subprocess, "run", side_effect=git) as processo:
                args = (url, "sintetico", "copia", PAI, {"x": b"x"}, SHA, lambda: None)
                if ponta == NOVO:
                    self.assertEqual(m.via_git(*args, config=CFG), NOVO)
                else:
                    self.assertRaises(subprocess.TimeoutExpired, m.via_git, *args, config=CFG)
                self.assertEqual([c.args[0][3] for c in processo.call_args_list][-3:], ["ls-remote", "push", "ls-remote"])

    def test_fallback_reutiliza_selecao(self):
        origem, destino = par()
        normal = destino.side_effect
        def falha(path, body=None):
            if path == "/git/blobs":
                raise TimeoutError()
            return normal(path)
        destino.side_effect = falha
        itens = SELECAO | {"img.png": b"\0binario"}
        def transporte(branch, pai, arquivos, sha, conferir):
            self.assertEqual((branch, pai, arquivos, sha), ("gh-pages", SHA, itens, SHA))
            conferir()
            return NOVO
        git = Mock(side_effect=transporte)
        self.assertEqual(m.publicar(origem, destino, CFG, SHA, itens, git), NOVO)
        git.assert_called_once()

    @patch.object(m.time, "sleep")
    def test_outro_ramo_e_despacho_sem_confirmacao(self, pausa):
        _, destino = par()
        normal = destino.side_effect
        def responder(path, body=None, metodo=None):
            if path == "/pages":
                return {"build_type":"workflow"}
            if "/runs?" in path:
                return {"workflow_runs":[dict(head_branch="outro", display_title="publish-"+SHA, id=9)]}
            if path.endswith("/dispatches"):
                raise TimeoutError()
            return normal(path)
        destino.side_effect = responder
        self.assertRaisesRegex(TimeoutError, "inconclusivo", m.disparar, destino, CFG, SHA, Mock())
        posts = [c for c in destino.call_args_list if c.args[0].endswith("/dispatches")]
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0].args[2], "POST")
        self.assertEqual(pausa.call_args_list, [call(n) for n in (1, 2, 4, 8, 15)])
