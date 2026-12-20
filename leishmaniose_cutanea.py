"""Baixa figuras de artigos abertos (CC BY / CC0) sobre leishmaniose cutanea no Europe PMC.

Uso:  python leishmaniose_cutanea.py
Usa somente a biblioteca padrao do Python (3.8 ou mais novo).
Pode ser interrompido (Ctrl+C) e rodado de novo: continua de onde parou.
"""
import csv
import html
import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

API = "https://www.ebi.ac.uk/europepmc/webservices/rest"
CONSULTA = (
    "(TITLE:leishmaniasis OR TITLE:leishmaniosis OR TITLE:leishmaniases OR TITLE:leishmania) "
    'AND OPEN_ACCESS:Y AND (LICENSE:"cc by" OR LICENSE:"cc0")'
)
SAIDA = Path("leishmaniose")
XLINK = "{http://www.w3.org/1999/xlink}href"
EXTENSOES = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif")
ERROS_TEMPORARIOS = (429, 500, 502, 503, 504)

# Titulo sobre animais/vetores: o artigo inteiro e ignorado (a menos que cite humanos)
ANIMAL = re.compile(
    r"\b(cats?|feline|dogs?|canine|animals?|mice|mouse|murine|rats?|hamsters?|"
    r"sand ?fl(y|ies)|vectors?|phlebotomine|reservoirs?)\b",
    re.I,
)
HUMANO = re.compile(r"\b(humans?|patients?|man|woman|child|children|boy|girl)\b", re.I)
# Titulo sobre forma visceral (sem lesao de pele): ignorado, a menos que cite pele/cutanea
VISCERAL = re.compile(r"visceral|kala[- ]azar", re.I)
PELE = re.compile(r"cutaneous|mucocutaneous|mucosal|dermal|skin|ulcer|lesion", re.I)
# Legenda que indica imagem que nao e foto clinica
NAO_CLINICA = re.compile(
    r"histolog|histopatholog|microscop|micrograph|stain|h&e|hematoxylin|\bpas\b|grocott|giemsa|"
    r"leishman|smear|immunohisto|biopsy|cytolog|amastigote|promastigote|macrophage|"
    r"culture|colon(y|ies)|agar|phylogen|dendrogram|\bpcr\b|kdna|sequenc|\bgel\b|electrophor|"
    r"elisa|western blot|flow cytometry|cytokine|"
    r"radiograph|x-ray|tomograph|\bct\b|\bmri\b|ultraso|\bmap\b|flow ?chart|\bgraphs?\b|\bcharts?\b|"
    r"geographic distribution|distribution of cases|incidence|prevalence|number of|"
    r"sand ?fl(y|ies)|vector|\bcats?\b|feline|\bdogs?\b|canine|hamster|mice|mouse|murine",
    re.I,
)


def baixar(url, tentativas=5):
    """Baixa a URL. Repete com espera crescente se o servidor estiver instavel (503 etc.)."""
    pedido = urllib.request.Request(url, headers={"User-Agent": "dataset-leishmaniose/1.0"})
    for n in range(tentativas):
        try:
            with urllib.request.urlopen(pedido, timeout=120) as resposta:
                return resposta.read()
        except urllib.error.HTTPError as erro:
            if erro.code not in ERROS_TEMPORARIOS or n == tentativas - 1:
                raise
            time.sleep(5 * 2**n)
        except Exception:
            if n == tentativas - 1:
                raise
            time.sleep(5 * (n + 1))


def contar_artigos():
    parametros = urllib.parse.urlencode({"query": CONSULTA, "format": "json", "pageSize": 1})
    return json.loads(baixar(f"{API}/search?{parametros}")).get("hitCount", 0)


def buscar_artigos():
    """Entrega os artigos pagina a pagina, para o processamento comecar sem esperar a lista toda."""
    cursor = "*"
    pagina = 0
    while True:
        pagina += 1
        print(f"  (buscando a pagina {pagina} da lista de artigos...)", flush=True)
        parametros = urllib.parse.urlencode(
            {"query": CONSULTA, "format": "json", "pageSize": 100, "cursorMark": cursor}
        )
        try:
            dados = json.loads(baixar(f"{API}/search?{parametros}"))
        except Exception as erro:
            print(f"\nBusca interrompida na pagina {pagina}: {type(erro).__name__}: {erro}")
            print("Rode o script de novo: ele continua de onde parou.")
            return
        for item in dados["resultList"]["result"]:
            if item.get("pmcid"):
                yield item
        proximo = dados.get("nextCursorMark")
        if not proximo or proximo == cursor or not dados["resultList"]["result"]:
            return
        cursor = proximo


def limpar_titulo(titulo):
    """Tira as etiquetas <i>...</i> que o Europe PMC manda escapadas no titulo."""
    return " ".join(re.sub(r"<[^>]+>", "", html.unescape(titulo)).split())


def texto(elemento):
    return " ".join("".join(elemento.itertext()).split()) if elemento is not None else ""


def licenca_do_artigo(raiz):
    """Devolve a licenca se for CC BY ou CC0; caso contrario, None."""
    for lic in raiz.findall(".//article-meta//permissions/license"):
        conteudo = ET.tostring(lic, encoding="unicode").lower()
        if "creativecommons.org/licenses/by/" in conteudo:
            return "CC BY"
        if "creativecommons.org/publicdomain/zero" in conteudo:
            return "CC0"
    return None


def figuras(raiz):
    """(nome do arquivo, legenda) de cada figura sem permissao propria de terceiros."""
    for fig in raiz.iter("fig"):
        if fig.find(".//permissions") is not None:
            continue
        legenda = texto(fig.find("caption"))
        for grafico in fig.iter("graphic"):
            nome = grafico.get(XLINK)
            if nome:
                yield nome, legenda


def sem_extensao(nome):
    nome = nome.rsplit("/", 1)[-1]
    for ext in EXTENSOES:
        if nome.lower().endswith(ext):
            return nome[: -len(ext)].lower()
    return nome.lower()


def extrair_do_zip(conteudo_zip, nome_figura):
    with zipfile.ZipFile(io.BytesIO(conteudo_zip)) as z:
        for item in z.namelist():
            if item.lower().endswith(EXTENSOES) and sem_extensao(item) == sem_extensao(nome_figura):
                return item.rsplit(".", 1)[-1].lower(), z.read(item)
    return None


def processar(artigo):
    pmcid, titulo = artigo["pmcid"], limpar_titulo(artigo.get("title", ""))
    if ANIMAL.search(titulo) and not HUMANO.search(titulo):
        return []
    if VISCERAL.search(titulo) and not PELE.search(titulo):
        return []
    raiz = ET.fromstring(baixar(f"{API}/{pmcid}/fullTextXML"))
    licenca = licenca_do_artigo(raiz)
    lista = list(figuras(raiz))
    if not licenca or not lista:
        return []
    try:
        pacote = baixar(f"{API}/{pmcid}/supplementaryFiles")
    except urllib.error.HTTPError as erro:
        if erro.code == 404:  # artigo sem pacote de arquivos: nao ha imagens para baixar
            return []
        raise
    linhas = []
    for numero, (nome, legenda) in enumerate(lista, 1):
        achado = extrair_do_zip(pacote, nome)
        if not achado:
            continue
        ext, dados = achado
        pasta = "descartadas" if NAO_CLINICA.search(legenda) else "candidatas"
        destino = SAIDA / pasta / f"{pmcid}_fig{numero}.{ext}"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(dados)
        linhas.append(
            {
                "arquivo": destino.as_posix(),
                "pmcid": pmcid,
                "licenca": licenca,
                "titulo": titulo,
                "legenda": legenda,
                "link": f"https://europepmc.org/article/PMC/{pmcid}",
            }
        )
    return linhas


def main():
    SAIDA.mkdir(exist_ok=True)
    manifesto = SAIDA / "manifesto.csv"
    progresso = SAIDA / "processados.txt"  # todo artigo concluido, mesmo sem figuras
    campos = ["arquivo", "pmcid", "licenca", "titulo", "legenda", "link"]
    feitos = set()
    if manifesto.exists():
        with manifesto.open(encoding="utf-8-sig", newline="") as f:
            feitos |= {linha["pmcid"] for linha in csv.DictReader(f)}
    if progresso.exists():
        feitos |= set(progresso.read_text(encoding="utf-8").split())
    novo = not manifesto.exists()

    total_busca = contar_artigos()
    print(f"Artigos na busca: {total_busca} | ja processados antes: {len(feitos)}")
    print("Os artigos sao processados a medida que a lista chega (a lista toda demora).\n", flush=True)
    total = {"candidatas": 0, "descartadas": 0}
    erros = 0
    with manifesto.open("a", encoding="utf-8-sig" if novo else "utf-8", newline="") as f, progresso.open(
        "a", encoding="utf-8"
    ) as arq_progresso:
        escritor = csv.DictWriter(f, fieldnames=campos)
        if novo:
            escritor.writeheader()
        for i, artigo in enumerate(buscar_artigos(), 1):
            if artigo["pmcid"] in feitos:
                continue
            try:
                linhas = processar(artigo)
            except Exception as erro:
                erros += 1
                print(f"[{i}/{total_busca}] {artigo['pmcid']} ERRO: {type(erro).__name__}: {erro}", flush=True)
                continue
            escritor.writerows(linhas)
            f.flush()
            arq_progresso.write(artigo["pmcid"] + "\n")
            arq_progresso.flush()
            for linha in linhas:
                total["candidatas" if "/candidatas/" in linha["arquivo"] else "descartadas"] += 1
            print(f"[{i}/{total_busca}] {artigo['pmcid']}: {len(linhas)} figura(s)", flush=True)
            time.sleep(0.3)
    print(
        f"\nFim. Candidatas: {total['candidatas']} | Descartadas: {total['descartadas']} "
        f"| Artigos com erro: {erros}"
    )


if __name__ == "__main__":
    main()