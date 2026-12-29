# GuinalzID/mirroring-from-free-to-paid · FT-028 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from io import BytesIO
import unittest
from unittest.mock import patch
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
