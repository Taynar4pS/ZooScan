"""Diagnostico completo do script de leishmaniose em uma unica execucao.

Uso:  coloque este arquivo na MESMA pasta do script de leishmaniose e rode
      python Diagnostico.py
      (ou, se quiser apontar o script: python Diagnostico.py leishmaniose_cutanea.py)
O script e localizado automaticamente. Nao altera o original.
Grava so em ./teste_diagnostico/.
Depois copie TODA a saida do terminal e envie na conversa.
"""
import importlib.util
import itertools
import json
import platform
import sys
import time
import traceback
import urllib.error
import urllib.parse
from pathlib import Path

PASTA = Path(__file__).resolve().parent


def titulo(texto):
    print(f"\n=== {texto} ===")


def localizar_script():
    """Argumento da linha de comando, ou o .py da pasta que contem a busca de leishmaniose."""
    if len(sys.argv) > 1:
        candidato = Path(sys.argv[1])
        return candidato if candidato.is_absolute() else PASTA / candidato
    for p in sorted(PASTA.glob("*.py")):
        if p.resolve() == Path(__file__).resolve():
            continue
        try:
            conteudo = p.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            continue
        if "leishmania" in conteudo and "consulta" in conteudo and "europepmc" in conteudo:
            return p
    return None


titulo("1. Ambiente")
print("Python:", sys.version.split()[0], "|", platform.platform())
print("Pasta atual:", Path.cwd())
print("Arquivos .py nesta pasta:", [p.name for p in sorted(PASTA.glob("*.py"))])
ALVO = localizar_script()
print("Script de leishmaniose:", ALVO)
if ALVO is None or not ALVO.exists():
    print("PARE AQUI: nao achei o script de leishmaniose nesta pasta.")
    print("Rode de novo informando o nome:  python Diagnostico.py NOME_DO_SCRIPT.py")
    raise SystemExit(1)

titulo("2. Importar o script")
try:
    spec = importlib.util.spec_from_file_location("lm", ALVO)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    print("OK: script importado sem erro de sintaxe")
except Exception:
    traceback.print_exc()
    print("PARE AQUI: o script nao importa (erro acima).")
    raise SystemExit(1)

faltando = [n for n in ("API", "CONSULTA", "SAIDA", "baixar", "buscar_artigos", "processar") if not hasattr(m, n)]
if faltando:
    print("PARE AQUI: este arquivo nao tem o que o diagnostico espera:", faltando)
    print("Ele e mesmo o baixar_leishmaniose.py que enviei? Confira o conteudo do arquivo.")
    raise SystemExit(1)
print("Consulta usada:", m.CONSULTA)

m.SAIDA = Path("teste_diagnostico")
m.SAIDA.mkdir(exist_ok=True)

titulo("3. Teste dos filtros (sem internet)")
legendas = [
    ("Clinical photograph of an ulcerated lesion on the forearm", "candidatas"),
    ("Patient history and lesion before treatment", "candidatas"),
    ("Giemsa-stained smear showing amastigotes", "descartadas"),
    ("Histopathology (H&E) of skin biopsy", "descartadas"),
    ("Geographic distribution of cases by municipality", "descartadas"),
]
for legenda, esperado in legendas:
    obtido = "descartadas" if m.NAO_CLINICA.search(legenda) else "candidatas"
    print(("OK        " if obtido == esperado else "DIFERENTE "), obtido, "|", legenda)

titulo("4. Conexao com o Europe PMC e contagem da busca")
try:
    t0 = time.time()
    url = f"{m.API}/search?" + urllib.parse.urlencode(
        {"query": m.CONSULTA, "format": "json", "pageSize": 1}
    )
    dados = json.loads(m.baixar(url, tentativas=1))
    print(f"OK em {time.time() - t0:.1f}s | resultados (hitCount): {dados.get('hitCount')}")
except urllib.error.HTTPError as erro:
    print("HTTPError:", erro.code, erro.reason)
    print("Corpo da resposta:", erro.read()[:400])
    print("PARE AQUI: a busca foi recusada.")
    raise SystemExit(1)
except Exception:
    traceback.print_exc()
    print("PARE AQUI: sem acesso ao Europe PMC (rede, proxy, antivirus ou SSL).")
    raise SystemExit(1)

titulo("5. Paginacao (2 primeiras paginas)")
artigos = []
try:
    t0 = time.time()
    cursor = "*"
    for pagina in (1, 2):
        url = f"{m.API}/search?" + urllib.parse.urlencode(
            {"query": m.CONSULTA, "format": "json", "pageSize": 100, "cursorMark": cursor}
        )
        d = json.loads(m.baixar(url, tentativas=1))
        itens = d["resultList"]["result"]
        com_pmc = [i for i in itens if i.get("pmcid")]
        artigos += com_pmc
        print(f"pagina {pagina}: {len(itens)} itens, {len(com_pmc)} com PMCID, {time.time() - t0:.1f}s")
        cursor = d.get("nextCursorMark")
        if not cursor:
            break
except Exception:
    traceback.print_exc()

titulo("6. Processar 6 artigos de verdade")
ok = erro_n = 0
for art in itertools.islice(artigos, 6):
    try:
        linhas = m.processar(art)
        ok += 1
        print(art["pmcid"], "->", len(linhas), "figura(s) |", art.get("title", "")[:60])
    except Exception as e:
        erro_n += 1
        print(art["pmcid"], "ERRO:", type(e).__name__, e)
        traceback.print_exc(limit=3)
    time.sleep(0.3)
print(f"Processados sem erro: {ok} | com erro: {erro_n}")
arquivos = list(m.SAIDA.rglob("*.*"))
print("Arquivos gravados em teste_diagnostico/:", len(arquivos))

titulo("FIM")
print("Copie toda a saida acima e envie na conversa.")
