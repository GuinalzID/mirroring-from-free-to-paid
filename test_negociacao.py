# GuinalzID/mirroring-from-free-to-paid · FT-028 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from io import BytesIO
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from workflows import transicao as t, mirror as m


class CDN(unittest.TestCase):
    def test_negociacao(self):
        url = "https://example.org/"
        conteudo = {"index.html":b"html", "p/rota.html":b"rota", "mirror-version.txt":b"a"*40}
        alteracao = {}
        def responder(req, timeout):
            nome = req.selector.split("?")[0].strip("/") or "index.html"
            self.assertEqual(req.get_header("Accept-encoding"), "identity")
            dados = alteracao.get(nome, conteudo[nome])
            if req.get_header("Accept") != "*/*":
                dados += b"x"*367
            resp = BytesIO(dados)
            resp.status = 200
            return resp
        self.assertEqual(len(responder(Request(url, headers={"Accept-Encoding":"identity"}), 1).read()),371)
        with patch.object(t, "build_opener") as a, patch.object(m, "build_opener") as b:
            a.return_value.open.side_effect = b.return_value.open.side_effect = responder
            itens = t.inventario(conteudo)
            t.prova(url, itens, ["","index.html","p/rota.html"])
            self.assertTrue(m.verificar_http(url, "a"*40, b"html", {"p/rota.html":b"rota"}))
            for dados in (b"rota!", b"rot", b"ROTA"):
                alteracao["p/rota.html"] = dados
                self.assertRaisesRegex(ValueError, "^HTTPS_DIVERGENTE_PREVIA_ROTA$", t.prova,
                                       url, itens, ["p/rota.html"], "PREVIA")
                self.assertFalse(m.verificar_http(url, "a"*40, b"html", {"p/rota.html":b"rota"}))
            alteracao["index.html"] = b"html<script>"
            self.assertRaisesRegex(ValueError, "CAPTURA_RAIZ", t.prova, url, itens, [""], "CAPTURA")
            self.assertRaisesRegex(ValueError, "RESERVA_INDICE", t.prova, url, itens, ["index.html"], "RESERVA")
            self.assertRaises(ValueError, t.obter, "http://example.org/", 3)
        for classe in (t.Direto,m.SemRedirecionamento):
            self.assertIsNone(classe().redirect_request(None,None,302,"",{},url))

    def test_identidade_publica_sem_credenciais(self):
        """O cliente público se identifica como a API sem herdar os seus cabeçalhos."""
        base = "https://site.example/"
        with patch.object(m, "build_opener") as abrir:
            get = abrir.return_value.open
            def resposta(dados):
                r = BytesIO(dados)
                r.status = 200
                return r
            get.side_effect = [resposta(b"{}"), resposta(b"a"*40), resposta(b"site"), resposta(b"rota")]
            m.canal("O/P", "privado")("/git/ref/heads/main")
            self.assertTrue(m.verificar_http(base, "a"*40, b"site", {"outra.html": b"rota"}))
            api, *publicas = [c.args[0] for c in get.call_args_list]
            self.assertEqual(api.get_header("User-agent"), "guinalzid-mirror/1")
            self.assertTrue(api.has_header("Authorization"))
            for req, nome in zip(publicas, ("mirror-version.txt", "index.html", "outra.html"), strict=True):
                self.assertEqual(req.full_url, base+nome+"?rev="+"a"*40)
                self.assertEqual(req.get_method(), "GET")
                self.assertEqual(dict(req.header_items()), {
                    "User-agent": api.get_header("User-agent"), "Cache-control": "no-cache",
                    "Accept": "*/*", "Accept-encoding": "identity"})
            self.assertIsNone(abrir.call_args.args[0].redirect_request())

    def test_bloqueio_nao_troca_identidade(self):
        """Recusa do proxy no marcador ou no índice encerra a prova sem fallback."""
        for codigo in (302, 403):
            for indice in (False, True):
                with self.subTest(codigo=codigo, indice=indice), patch.object(m, "build_opener") as abrir:
                    reqs = abrir.return_value.open
                    marcador = BytesIO(b"a"*40)
                    marcador.status = 200
                    erro = HTTPError("https://site.example/", codigo, "bloqueado", {}, None)
                    self.addCleanup(erro.close)
                    reqs.side_effect = ([marcador] if indice else []) + [erro]
                    with self.assertRaises(HTTPError) as falha:
                        m.verificar_http("https://site.example/", "a"*40, "b"*64, por_sha256=True)
                    self.assertEqual(falha.exception.code, codigo)
                    self.assertEqual(reqs.call_count, 1 + indice)
                    for chamada in reqs.call_args_list:
                        req = chamada.args[0]
                        self.assertEqual(req.get_header("User-agent"), "guinalzid-mirror/1")
                        self.assertFalse(req.has_header("Authorization"))
