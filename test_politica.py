# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Issue #4 · validação do inventário público e prova HTTPS isolada no Linux."""
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
from pathlib import Path
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.request import HTTPSHandler, ProxyHandler, build_opener
import zipfile

from workflows import mirror as m
from test_mirror import SHA
from test_promocao import build

HISTORICO = "p/serie:a/post/index.html"
MODELOS = {"modelo." + ext: b"\0sintetico-" + ext.encode() for ext in ("ai", "cdr", "psd")}


def autorizar(arquivos):
    """A política fica no chamador e não no pacote gerado."""
    return {"versao": 1, "arquivos": {n: {"tipo": n.rsplit(".", 1)[1], "bytes": len(b),
                                         "sha256": hashlib.sha256(b).hexdigest()} for n, b in arquivos.items()}}


def validar(arquivos, politica="volume", regras=None):
    with zipfile.ZipFile(io.BytesIO(build({"index.html": b"A", **arquivos}))) as z:
        return m.pacote(None, "pages", politica, z, politica_publica=regras)


class Politica(unittest.TestCase):
    def test_matriz(self):
        comuns = {"logo.webp": b"x", "p/serie-a/post/index.html": b"y"}
        volume = {"lib/2-0-4/mod.mjs": b"a", "lib/2.0.4/mod.mjs": b"b", "lib/2.0.4/LICENSE": b"c",
                  "logo.gif": b"GIF89a"}
        validar(comuns, "padrao")
        validar({**comuns, **volume})
        for nome, dados in {**volume, **MODELOS, HISTORICO: b"leitura"}.items():
            self.assertRaises(ValueError, validar, {nome: dados}, "padrao")
        for nome, dados in {**MODELOS, HISTORICO: b"leitura"}.items():
            self.assertRaises(ValueError, validar, {nome: dados})
        regras = autorizar(MODELOS)
        validar(MODELOS, regras=regras)
        self.assertRaises(ValueError, validar, MODELOS, "padrao", regras)
        self.assertRaises(ValueError, validar, {**MODELOS, "outro.ai": b"qualquer"}, "volume", regras)
        self.assertRaises(ValueError, validar, {**MODELOS, "modelo.ai": b"x"*len(MODELOS["modelo.ai"])}, "volume", regras)
        for chave, valor in (("tipo", "pdf"), ("sha256", "f"*64), ("bytes", True), ("bytes", 42)):
            alterada = autorizar(MODELOS)
            alterada["arquivos"]["modelo.ai"][chave] = valor
            self.assertRaises(ValueError, validar, MODELOS, "volume", alterada)
        self.assertRaises(ValueError, validar, MODELOS, "volume", dict(regras, versao=2))

    def test_recusas(self):
        for nome in ("/a.html", "C:/x.html", "p/C:a/x.html", "a/../a.gif", "a/./x.gif", ".git/a.html",
                     "dir/.oculto", ".env", "a//b.html", "p/a..b/x.html", "x\\a.html", "a%2fb.html",
                     "cmd.exe", "mirror-version.txt", "secret.json", "a.ps1", "lib/.2.0/mod.mjs"):
            with self.subTest(nome=nome):
                item = {nome: b"x"}
                self.assertRaises(ValueError, validar, item, "volume", autorizar(item))
        for dupla in (("a.gif", "A.gif"), ("a.gif", "a.gif/x.gif"), ("LIB/a.gif", "lib/b.gif")):
            self.assertRaisesRegex(m.Recusa, "COLISAO", validar, dict.fromkeys(dupla, b"x"))
        self.assertRaisesRegex(m.Recusa, "SEGREDO", validar, {"modelo.ai": b"ghp_"+b"x"*40},
                               "volume", autorizar({"modelo.ai": b"ghp_"+b"x"*40}))
        with zipfile.ZipFile(io.BytesIO(build({"index.html": b"A"}, "politica_publica.json"))) as z:
            self.assertRaisesRegex(m.Recusa, "INVENTARIO_ZIP", m.pacote, None, "pages", "volume", z)

    def test_plataforma(self):
        dados = {HISTORICO: b"html"}
        with patch.object(sys, "platform", "win32"):
            self.assertRaisesRegex(m.Recusa, "PLATAFORMA", validar, dados, "volume", autorizar(dados))
        self.assertRaisesRegex(m.Recusa, "PLATAFORMA", m.validar_caminho, HISTORICO,
                               "pages", "volume", None, autorizar(dados)["arquivos"], {})

    @unittest.skipUnless(sys.platform == "linux", "Caminhos históricos requerem Linux")
    def test_git_https_reversao(self):
        """Comparar os bytes de cada URL via TLS com confiança local e restaurar por avanço."""
        individuais = {**MODELOS, HISTORICO: b"<p>URL preservada</p>"}
        dados = {**individuais, "lib/2.0.4/LICENSE": b"Licenca sintetica\n", "logo.gif": b"GIF89a",
                 "lib/2.0.4/mod.mjs": b"export const versao = 2;"}
        pacote = validar(dados, regras=autorizar(individuais))
        with TemporaryDirectory() as tmp:
            site = Path(tmp)/"destino"
            site.mkdir()

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=site, timeout=20).decode().strip()

            git("init", "-q", "-b", "gh-pages")
            (site/"index.html").write_bytes(b"anterior")
            git("add", "index.html")
            git("-c", "user.name=Teste", "-c", "user.email=ci@example.org", "commit", "-qm", "base")
            pai = git("rev-parse", "HEAD")
            git("switch", "-qc", "controle")
            revisao = m.via_git(site.as_uri(), None, "gh-pages", pai, pacote, SHA, lambda: None)
            git("switch", "-q", "gh-pages")
            # Certificado descartável com SAN local. Não alterar a confiança global do runner.
            cert, key = Path(tmp)/"cert.pem", Path(tmp)/"key.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                            "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                            "-keyout", key, "-out", cert], check=True, capture_output=True, timeout=30)
            contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            contexto.load_cert_chain(cert, key)
            cliente = build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context(cafile=cert)))
            with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=site)) as servidor:
                servidor.socket = contexto.wrap_socket(servidor.socket, server_side=True)
                thread = Thread(target=servidor.serve_forever, daemon=True)
                thread.start()
                try:
                    for nome, esperado in dados.items():
                        with cliente.open(f"https://127.0.0.1:{servidor.server_port}/{nome}", timeout=5) as resp:
                            self.assertEqual(resp.status, 200)
                            self.assertEqual(resp.read(), esperado)
                finally:
                    servidor.shutdown()
                    thread.join(5)
            git("switch", "-q", "controle")
            volta = m.via_git(site.as_uri(), None, "gh-pages", revisao, {"index.html": b"anterior"}, SHA, lambda: None)
            self.assertEqual(git("rev-parse", volta+"^"), revisao)
            self.assertEqual(git("rev-parse", volta+"^{tree}"), git("rev-parse", pai+"^{tree}"))
