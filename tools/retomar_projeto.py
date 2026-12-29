# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md · FT-054
# SPDX-License-Identifier: MPL-2.0
"""Diário privado do operador. Uma consulta explícita ao motor por retomada, sem despacho."""
import argparse
from contextlib import closing, contextmanager
import hashlib
from http.client import IncompleteRead
import json
import os
from pathlib import Path
import re
import runpy
import sqlite3
import sys
from types import SimpleNamespace

# Carregar o controle da biblioteca confiável, nunca Python do diretório do consumidor.
M = SimpleNamespace(**{k: v for k, v in runpy.run_path(str(
    Path(__file__).resolve().parents[1] / "workflows/mirror.py")).items() if not k.startswith("_")})


def codificar(objeto):
    """Serialização estável para comparar repetições entre processos."""
    return json.dumps(objeto, sort_keys=True, separators=(",", ":"))


def controle():
    """Ler a política do checkout integrado, sem token de transporte."""
    bruto = M.ler_local(Path("."), M.CONFIG, M.MANIFESTO)
    dados, _ = M.configuracao(bruto)
    M.exigir(dados.get("perfil") == "projeto" and M.habilitada(dados)
             and dados.get("aguardar") is False and dados.get("politica_publica") is None)
    return dados, bruto


@contextmanager
def diario(pasta, dados, criar=False):
    """Usar diretório privado preexistente e um banco por par. Nunca recriar na leitura."""
    M.exigir(pasta.is_absolute() and ".." not in pasta.parts and pasta.is_dir()
             and all(not p.is_symlink() and not p.is_junction() for p in (pasta, *pasta.parents)))
    # Impedir que uma seleção ou um commit da origem carregue o diário privado.
    M.checar(not pasta.is_relative_to(Path.cwd().resolve()) and
             all(not (p / ".git").exists() for p in (pasta, *pasta.parents)), "DIARIO_NO_CHECKOUT")
    if os.name == "posix":
        M.exigir(pasta.stat().st_uid == os.getuid() and not pasta.stat().st_mode & 0o077)
    arquivo = pasta / f"mirror-{dados['origem_id']}-{dados['destino_id']}.sqlite3"
    M.exigir(not arquivo.is_symlink() and not arquivo.is_junction())
    if arquivo.exists():
        M.exigir(arquivo.is_file() and arquivo.stat().st_nlink == 1)
    # A criação é exclusiva do primeiro registro. Perda do banco não autoriza retomada vazia.
    uri = arquivo.as_uri() + ("?mode=rwc" if criar else "?mode=rw")
    with closing(sqlite3.connect(uri, uri=True, timeout=5, isolation_level=None)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        if criar:
            db.execute("""CREATE TABLE IF NOT EXISTS entregas (
                ordem INTEGER PRIMARY KEY, chave TEXT UNIQUE NOT NULL, pedido TEXT NOT NULL,
                execucao INTEGER NOT NULL, tentativa INTEGER NOT NULL, recibo TEXT)""")
        yield db


def atual(db):
    """Ler o último registro. Um recibo antigo nunca basta para autorizar divulgação."""
    return db.execute("SELECT chave,pedido,recibo FROM entregas ORDER BY ordem DESC LIMIT 1").fetchone()


def registrar(db, pedido, anterior):
    """Registrar outputs aprovados. Avançar só a partir da chave esperada e sem regressão."""
    for campo in ("origem", "replica", "arvore"):
        M.exigir(re.fullmatch("[a-f0-9]{40}", pedido[campo]) and pedido[campo] != "0"*40)
    run, tentativa = pedido["execucao"], pedido["tentativa"]
    M.exigir(all(type(n) is int and 0 < n < 2**63 for n in (run, tentativa)))
    texto = codificar(pedido)
    chave = hashlib.sha256(texto.encode()).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        ultimo = atual(db)
        if ultimo and ultimo[:2] == (chave, texto):
            return dict(estado="registrado", chave=chave, novo=False)
        M.checar((ultimo[0] if ultimo else None) == anterior, "DIARIO_ALTERADO")
        M.checar(not db.execute("SELECT 1 FROM entregas WHERE chave=?", (chave,)).fetchone(),
                 "REGISTRO_SUPERADO")
        # A mudança de autorização não pode reabrir uma prova já gravada, inclusive no histórico.
        alternativo = dict(pedido)
        if not alternativo.pop("automatico", False):
            alternativo["automatico"] = True
        outra = hashlib.sha256(codificar(alternativo).encode()).hexdigest()
        M.checar(not db.execute("SELECT 1 FROM entregas WHERE chave=? AND recibo IS NOT NULL",
                                (outra,)).fetchone(), "ENTREGA_CONFIRMADA")
        previo = db.execute("SELECT tentativa,pedido FROM entregas WHERE execucao=? ORDER BY ordem DESC LIMIT 1",
                            (run,)).fetchone()
        if previo:
            original = json.loads(previo[1])
            M.checar(tentativa >= previo[0] and all(original[k] == pedido[k] for k in ("replica", "arvore")),
                     "EXECUCAO_DIVERGENTE")
        db.execute("INSERT INTO entregas(chave,pedido,execucao,tentativa) VALUES(?,?,?,?)",
                   (chave, texto, run, tentativa))
    return dict(estado="registrado", chave=chave, novo=True)


def confirmar(db, chave, dados, bruto, entrada, *, automatico=False):
    """Retomar uma única entrega. Nunca sustentar um runner à espera do destino."""
    registro = atual(db)
    M.checar(registro and hashlib.sha256(registro[1].encode()).hexdigest() == registro[0],
             "DIARIO_ALTERADO")
    pedido = json.loads(registro[1], object_pairs_hook=M.unicos)
    # O consentimento integra a chave do diário, não os dados recebidos do destino.
    autorizado = pedido.pop("automatico", False)
    if automatico:
        if registro[2] is not None:
            return dict(estado="sem_pendencia")
        if autorizado is not True:
            return dict(estado="manual")
        chave = registro[0]
    M.checar(registro[0] == chave, "DIARIO_ALTERADO")
    M.exigir(pedido["politica"] == hashlib.sha256(bruto).hexdigest())
    origem = M.canal(dados["origem"], os.environ["ORIGIN_TOKEN"])
    dados = M.resolver_destino(origem, dados)
    destino = M.canal(dados["destino"], os.environ["MIRROR_READ_TOKEN"])
    try:
        prova = M.consultar_projeto(origem, destino, dados, bruto, pedido["origem"], entrada=entrada,
                                    recibo=SimpleNamespace(**pedido))
    except M.Recusa as erro:
        if not automatico or str(erro) != "PUBLICACAO_PENDENTE":
            raise
        M.checar(atual(db) == registro, "DIARIO_ALTERADO")
        return dict(estado="pendente", chave=chave)
    M.exigir(prova["estado"] == "confirmado" and all(prova[k] == v for k, v in pedido.items() if k != "politica")
             and all(prova[k] == dados[k] for k in ("origem_id", "destino_id")))
    texto = codificar(prova)
    with db:
        db.execute("BEGIN IMMEDIATE")
        ultimo = atual(db)
        M.checar(ultimo and ultimo[:2] == registro[:2], "DIARIO_ALTERADO")
        M.checar(ultimo[2] in (None, texto), "RECIBO_DIVERGENTE")
        if ultimo[2] is None:
            db.execute("UPDATE entregas SET recibo=? WHERE chave=?", (texto, chave))
    if automatico and ultimo[2] is not None:
        # Outra retomada concluiu entre a leitura e a transação.
        return dict(estado="sem_pendencia")
    return dict(estado="confirmado", chave=chave, novo=ultimo[2] is None, recibo=prova)


def executar(argv):
    """Distinguir registro, consulta histórica e confirmação vigente por chave."""
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--diario", type=Path, required=True)
    modos = cli.add_subparsers(dest="acao", required=True)
    gravar = modos.add_parser("registrar", allow_abbrev=False)
    for campo in ("origem", "replica", "arvore", "execucao", "tentativa"):
        gravar.add_argument("--" + campo, type=int if campo in ("execucao", "tentativa") else str, required=True)
    gravar.add_argument("--anterior")
    gravar.add_argument("--automatico", action="store_true",
                        help="autorizar o agendador a conferir esta entrega e tentativa")
    agenda = modos.add_parser("processar", allow_abbrev=False,
                              help="consultar uma vez a pendência autorizada e sair")
    agenda.add_argument("--entrada", type=Path)
    retomar = modos.add_parser("confirmar", allow_abbrev=False)
    retomar.add_argument("--chave", required=True)
    retomar.add_argument("--entrada", type=Path)
    modos.add_parser("consultar").add_argument("--chave")
    args = cli.parse_args(argv)
    dados, bruto = controle()
    with diario(args.diario, dados, args.acao == "registrar" and args.anterior is None) as db:
        if args.acao == "registrar":
            pedido = dict(origem=args.origem, replica=args.replica, arvore=args.arvore,
                          execucao=args.execucao, tentativa=args.tentativa, politica=hashlib.sha256(bruto).hexdigest())
            if args.automatico:
                pedido["automatico"] = True
            return registrar(db, pedido, args.anterior)
        if args.acao == "processar":
            return confirmar(db, None, dados, bruto, args.entrada, automatico=True)
        if args.acao == "confirmar":
            return confirmar(db, args.chave, dados, bruto, args.entrada)
        linha = (db.execute("SELECT chave,pedido,recibo FROM entregas WHERE chave=?", (args.chave,)).fetchone()
                 if args.chave else atual(db))
        M.checar(linha, "REGISTRO_AUSENTE")
        return dict(estado="historico", chave=linha[0], pedido=json.loads(linha[1]),
                    recibo=json.loads(linha[2]) if linha[2] else None)


if __name__ == "__main__":
    try:
        print(codificar(executar(sys.argv[1:])))
    except M.Recusa as erro:
        raise SystemExit(f"Retomada recusada ({erro}).") from None
    except (ValueError, KeyError, TypeError, OSError, IncompleteRead, sqlite3.Error) as erro:
        raise SystemExit(f"Operação incompleta ({type(erro).__name__}). Confira o diário e a entrega.") from None
