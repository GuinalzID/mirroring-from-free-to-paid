# GuinalzID/mirroring-from-free-to-paid · FT-010 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Mesclar somente os arquivos do produto. Atualização local somente por opção explícita."""
import argparse
import sys
import os
import hashlib
from tempfile import mkdtemp
from tempfile import NamedTemporaryFile
from pathlib import Path

PRODUTO = "guinalzid-mirroring-from-free-to-paid"
BASE = ".github/guinalzid/mirroring-from-free-to-paid"
MODELOS = ("mirror.py", "mirror-reusable.yml", "push.yml", "publish.yml")

# SHA-256 por componente dos ZIPs oficiais v0.0.3 a v0.0.18.
ANTERIORES = {
    "mirror-reusable.yml": {
        "a35d93fe416da46a8a0dc9dffef25a1ef71fa36109c0d4b97ad7d1140a168fd5",
        "72edd435f1ac95b5094fe682b7940b074bb2b13d206af2957452433ef2a7e3d3",
        "410530d08d482ecbdaca77b5386308d56c8a5b6364878dbccee7a12dba08711d",
    },
    "mirror.py": {
        "b81f996a380ce4388320d832a30527455c68aa44fd397ea61e0f25582cd6520b",
        "62c66ef56f9d62446bb6f5405ba0710026a64b18a3a9f486b8b3a1491abd07e4",
        "494c9e6f918094f24c1097122aba1f154f8cf2f8c3725cd9060d3eb3c8c28272",
        "62a4881b6a70566da259e65da3d0409f17ec72f52f60adfbad470f413c588907",
        "600ab2166212a50f85df96517c8d603d14e8b5e96a66fa6571cb3d9678477eb1",
        "d4470b48748d2e1e3356b428b811e1cd8cf23f46acf228e64d6c0874bc24974a",
        "fef400aa8292bb8af8c3a7469c90fc6243a1422d33e208f1fd5ecea42e620c7f",
    },
    "publish.yml": {
        "4fc35225adbe32bb48d3fc5ffbbd80d9508cd0225d48de8221423ed40369d096",
        "315caead3493f364a06f8760a37dd71e73fc2798af804917e465ae251164c2cf",
        "2cc524fe7e8ed4c6ba1cbd51a12ab968e56173e39a4987f926e070897d03e6d5",
    },
    "push.yml": {
        "2cae561701b31d3354d788110598ea89157d419481c90dbff1485327636fa897",
    },
    "transicao.py": {
        "09b759deb3f55d931296c9e4e0439a92efd199d8915b649dd7583712c7de2436",
        "e271cdffd4495ec2862c7da9601f7c279eb3753bd5a0429d45813a33b76b38da",
        "171b9576d39e6b15ffa3bd6eacf8605ce81b4bcaf20091a0fd0f39764fa5f737",
        "3e118ca31f97320b8cb94228a4ba7bc0c4fd52a35522fbab3878c71c21ce2065",
        "4c6a14463816c3ddcaf22ddee6417bda09af6cfa3409238d517d861b8800b4e7",
    },
    "transicao.yml": {
        "2877d7df410e3a79c5fa3aec22e892e62d6c5a259d749bf763f12303fb2fbddd",
    },
}
ATUAIS = {
    "mirror-reusable.yml": "ff3fe1de4726df0319dec27fbbf7807814fcff230bef66a434108a529a6b692e",
    "mirror.py": "5a575fc83451551f198566d2743bb8cc789a9f812e55ad910a9078578dca5dbb",
    "publish.yml": "83daf54bc1ec2c435ab1aebe7c38fc88139999c080c439dc2687c7b20f98fb74",
    "push.yml": "1fb8eadf6a6ae478c7854c871804ad71b48235fa1b9e437c313da03569b88f60",
    "transicao.py": "cb230fba4ec8a59e5fcca6297ef4e4a883f69b18cbe1b26f95f166f92d16616f",
    "transicao.yml": "dea0993aaf0ffe81754f4e7161a75e25033256b553b097cc61efeec21d7ca5d9",
}


def relativo_modelo(nome):
    if nome not in ATUAIS:
        raise ValueError("Componente desconhecido")
    return BASE + "/" + nome if nome.endswith(".py") else ".github/workflows/" + PRODUTO + "-" + nome


def conferir(caminho):
    if caminho.is_symlink() or caminho.is_junction() or caminho.is_mount():
        raise ValueError(f"Vínculo ou montagem recusada em {caminho}")


def gravar(destino, dados):
    """Publicar o arquivo completo por vínculo exclusivo no mesmo sistema de arquivos."""
    with NamedTemporaryFile(dir=destino.parent, prefix=".guinalzid-", delete=False) as temp:
        nome = Path(temp.name)
        try:
            temp.write(dados)
            temp.flush()
            os.fsync(temp.fileno())
            temp.close()
            os.link(nome, destino)
        finally:
            temp.close()
            nome.unlink(missing_ok=True)


def componente(raiz, relativo):
    destino = raiz
    for parte in Path(relativo).parts:
        if destino.exists():
            if not destino.is_dir() or (destino != raiz and (destino / ".git").exists()):
                raise ValueError(f"Diretório incompatível em {destino}")
            if any(p.name.casefold() == parte.casefold() and p.name != parte for p in destino.iterdir()):
                raise ValueError(f"Grafia incompatível para {parte} em {destino}")
        destino /= parte
        conferir(destino)
    return destino


def leitura(arquivo):
    conferir(arquivo)
    if not arquivo.exists():
        return None
    if not arquivo.is_file() or arquivo.stat().st_nlink != 1 or arquivo.stat().st_size > 2_000_000:
        raise ValueError(f"Arquivo incompatível em {arquivo}")
    return arquivo.read_bytes()


def aplicar_plano(raiz, plano, atualizar):
    # A reserva fica fora da árvore versionada. Nunca escrever sobre um arquivo concorrente.
    reserva = None
    if any(antes is not None for antes, _ in plano.values()):
        git = raiz / ".git"
        conferir(git)
        if not git.is_dir():
            raise ValueError("A substituição exige uma raiz com diretório .git local.")
        reserva = Path(mkdtemp(prefix="mirror-backup-", dir=git))
        print("Reserva dos originais", reserva, flush=True)
    iniciados = []
    try:
        for relativo, (antes, depois) in plano.items():
            alvo = componente(raiz, relativo)
            alvo.parent.mkdir(parents=True, exist_ok=True)
            if leitura(componente(raiz, relativo)) != antes:
                raise ValueError(f"Alteração concorrente em {relativo}")
            copia = None
            if antes is not None:
                copia = reserva / relativo
                copia.parent.mkdir(parents=True, exist_ok=True)
                alvo.rename(copia)
            iniciados.append((relativo, copia, depois, False))
            if copia and leitura(copia) != antes:
                raise ValueError(f"Original alterado durante a troca de {relativo}")
            gravar(alvo, depois)
            iniciados[-1] = (relativo, copia, depois, True)
            if leitura(alvo) != depois:
                raise ValueError(f"Falha na conferência de {relativo}")
    except BaseException as falha:
        if atualizar:
            for relativo, copia, depois, criado in reversed(iniciados):
                try:
                    alvo = componente(raiz, relativo)
                    if criado and leitura(alvo) == depois:
                        alvo.unlink()
                    if copia:
                        # Criação exclusiva preserva edições concorrentes e o backup original.
                        original = leitura(copia)
                        try:
                            gravar(alvo, original)
                        except OSError:
                            # Mesmo sem espaço, recolocar o original sem alocar novos dados.
                            os.link(copia, alvo)
                            copia.unlink()
                except (OSError, ValueError) as erro:
                    falha.add_note(f"Revisar {relativo} e reserva {reserva}: {erro}")
                    print(f"Recuperação manual de {relativo}. Confira {reserva}.")
        raise


def diagnosticar_consumo(raiz):
    """FT-049 · Avaliação conservadora do fluxo privado, sem executar hooks ou consultar contas."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        raise ValueError("Execute o diagnóstico localmente antes de habilitar o Actions.")
    raiz = raiz.absolute()
    if not raiz.is_dir() or raiz.resolve() != raiz or ".." in raiz.parts:
        raise ValueError("Use a raiz física do projeto.")
    conferir(raiz)
    dados = leitura(componente(raiz, BASE + "/destino.json"))
    perfil, publicar, esperar = None, None, None
    donos = {"origem": None, "destino": None}
    if dados is not None:
        # Usar o motor da distribuição, nunca módulos do repositório examinado.
        modelo = Path(__file__).resolve().parent / "workflows" / "mirror.py"
        codigo = leitura(modelo)
        if not codigo or hashlib.sha256(codigo.replace(b"\r\n", b"\n")).hexdigest() != ATUAIS["mirror.py"]:
            raise ValueError("Motor divergente.")
        motor = {"__name__": "motor_diagnostico", "__file__": str(modelo)}
        exec(compile(codigo, str(modelo), "exec"), motor)
        try:
            cfg, destino = motor["configuracao"](dados)
            perfil = cfg.get("perfil", "pages")
            publicar = motor["habilitada"](cfg)
            esperar = publicar and cfg.get("aguardar", True)
            donos = {k: v.split("/")[0] for k, v in (("origem", cfg["origem"]), ("destino", destino))}
        except (KeyError, TypeError, ValueError, AttributeError) as erro:
            raise ValueError("Configuração inválida para avaliar consumo.") from erro

    etapas = []
    def incluir(lado, etapa, classe, motivo):
        etapas.append(dict(lado=lado, conta=donos[lado], etapa=etapa, classe=classe, motivo=motivo))

    for lado in donos:
        incluir(lado, "hooks", "incerta", "Extensões do consumidor e serviços externos não avaliados.")
        incluir(lado, "cache", "franquia", "Se usado, o cache tem cota própria por repositório.")
        incluir(lado, "supervisor", "franquia", "Se habilitado, o agente usa Actions privado mesmo na consulta leve.")
        incluir(lado, "api", "incerta", "As operações remotas têm limites próprios.")
    incluir("origem", "preparo_e_envio", "franquia", "Runner privado para seleção, comparação e envio.")
    incluir("origem", "entrada_zip", "franquia", "Se houver upload, há armazenamento antes da comparação.")
    incluir("destino", "replica", "incerta", "O histórico pode crescer e há operações de API mesmo em igualdade.")
    if perfil is None:
        incluir("origem", "configuracao", "incerta", "Sem destino.json, considerar também as etapas opcionais.")
    if publicar is not False:
        if esperar is not False:
            incluir("origem", "espera", "franquia", "A espera ocupa o runner de origem.")
        if perfil in (None, "projeto"):
            incluir("destino", "build", "incerta", "O build e os testes próprios não têm cobertura demonstrada.")
        incluir("destino", "validacao_e_confirmacao", "incerta", "Verificar a réplica e conferir HTTPS pode ocupar runner privado.")
        incluir("destino", "artefato_pages", "franquia", "O armazenamento tem cota distinta de computação.")
        incluir("destino", "pages_padrao", "isenta", "Somente computação coberta por GitHub Pages em runner padrão.")
    bloqueios = [e["lado"] + "/" + e["etapa"] for e in etapas if e["classe"] != "isenta"]
    return dict(perfil=perfil, publicar=publicar, aguardar=esperar, etapas=etapas,
                consumo_zero_comprovado=not bloqueios, bloqueios=bloqueios)


def instalar(raiz, *, envio=False, pages=False, transicao=False, aplicar=False,
             atualizar=False, reutilizavel=False, relatar=False,
             supervisor=False, politica=None, hooks=None, supervisor_anterior=None,politica_anterior=None,agenda=None):
    raiz = raiz.absolute()
    if ".." in raiz.parts or not raiz.is_dir() or not (raiz / ".git").exists():
        raise ValueError("Informe a raiz de um repositório Git existente.")
    conferir(raiz)
    if raiz.resolve() != raiz:
        raise ValueError("Use o caminho físico da raiz.")
    if supervisor:
        if envio or pages or transicao or atualizar or reutilizavel:
            raise ValueError("Instale o supervisor separadamente dos controles do espelho.")
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        import adesao
        if politica_anterior and not supervisor_anterior:
            raise ValueError("A política anterior exige o pacote anterior verificado.")
        return adesao.instalar(raiz,politica,hooks,supervisor_anterior,aplicar,relatar,politica_anterior,agenda)
    if politica or hooks or supervisor_anterior or politica_anterior or agenda is not None:
        raise ValueError("Use --supervisor para configurar o agente.")
    modelos = Path(__file__).resolve().parent / "workflows"
    conferir(modelos)
    selecionados = [MODELOS[0]] if envio or reutilizavel or pages or not transicao else []
    if transicao:
        selecionados.extend(("transicao.py", "transicao.yml"))
    if envio:
        selecionados.extend(MODELOS[1:3])
    elif reutilizavel:
        selecionados.append(MODELOS[1])
    if pages:
        selecionados.append(MODELOS[3])
    plano = {}
    recusados = []
    for nome in selecionados:
        relativo = relativo_modelo(nome)
        dados = leitura(modelos / nome)
        if not dados or hashlib.sha256(dados).hexdigest() != ATUAIS[nome]:
            raise ValueError(f"Modelo não conferido em {nome}")
        antes = leitura(componente(raiz, relativo))
        if antes is None:
            estado = "novo"
        elif antes == dados:
            estado = "idêntico"
        elif hashlib.sha256(antes).hexdigest() in ANTERIORES[nome]:
            estado = "oficial anterior"
        else:
            estado = "divergente"
        if atualizar and antes is None and nome == "push.yml":
            estado = "novo (omitido para preservar o gatilho)"
        if relatar:
            print(estado, relativo)
        if estado == "divergente" or (estado == "oficial anterior" and not atualizar):
            recusados.append(relativo)
        elif estado in ("novo", "oficial anterior"):
            plano[relativo] = (antes, dados)
    if recusados:
        raise ValueError("Colisão em " + ", ".join(recusados) + ". Revise a diferença antes de instalar.")
    if aplicar:
        aplicar_plano(raiz, plano, atualizar)
    return list(plano)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("--envio", action="store_true", help="incluir os modelos de push e envio")
    parser.add_argument("--atualizar", action="store_true", help="substituir apenas versões oficiais reconhecidas")
    parser.add_argument("--reutilizavel", action="store_true", help="motor e envio reutilizável sem modelo de push")
    parser.add_argument("--pages", action="store_true", help="incluir o modelo opcional do Pages")
    parser.add_argument("--transicao", action="store_true", help="pré-publicação isolada no destino")
    parser.add_argument("--aplicar", action="store_true", help="executar o plano após a conferência")
    parser.add_argument("--supervisor", action="store_true", help="instalar somente o agente de atualização no anfitrião")
    parser.add_argument("--agenda", choices=("manual","horaria"),
                        help="somente --supervisor. Padrão manual. Mantém a escolha explícita em atualizações")
    parser.add_argument("--politica", type=Path, help="política declarativa do supervisor")
    parser.add_argument("--hooks", type=Path, help="pasta de extensões confiáveis do consumidor")
    parser.add_argument("--supervisor-anterior", type=Path, help="pasta da release anterior verificada")
    parser.add_argument("--politica-anterior", type=Path, help="política aprovada da adesão anterior")
    parser.add_argument("--consumo", choices=("diagnostico", "zero"),
                        help="avaliar localmente as duas contas ou exigir isenção integral antes da instalação")
    args = parser.parse_args()
    modo = vars(args).pop("consumo")
    if modo:
        import json
        try:
            relatorio = diagnosticar_consumo(args.raiz)
        except (OSError, ValueError) as erro:
            parser.exit(2, f"Diagnóstico incompleto. {erro}\n")
        print(json.dumps(relatorio, sort_keys=True))
        if modo == "zero" and not relatorio["consumo_zero_comprovado"]:
            parser.exit(2, "CONSUMO_ZERO_NAO_COMPROVADO. Ativação bloqueada.\n")
        if modo == "diagnostico" and args.aplicar:
            parser.exit(2, "Diagnóstico somente de leitura.\n")
        if not args.aplicar:
            sys.exit(0)
    try:
        novos = instalar(**vars(args), relatar=True)
    except (ValueError, OSError) as erro:
        parser.exit(1, f"Instalação interrompida. {erro}\n")
    print(len(novos), "arquivo(s).", "Aplicado." if args.aplicar else "Simulação sem escrita.")
