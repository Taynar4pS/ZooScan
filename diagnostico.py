from __future__ import annotations

import argparse
import csv
import hashlib
import logging
import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
AUG_SUFFIX_RE = re.compile(r"^(?P<base>.+?)[_-](?P<aug>\d{1,3})$")
PREFIX_RE = re.compile(r"^(?P<prefix>[A-Za-z]{2,5})[_-](?P<num>\d+)")


@dataclass(frozen=True)
class ImageRecord:
    rel_path: str
    abs_path: Path
    size_bytes: int
    sha256: str
    dhash: Optional[str]
    class_name: str
    source_bucket: str
    fold: str
    split: str
    stem_base: str
    is_aug_candidate: bool


def configure_logging(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("zooscan_audit")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)

    logger.addHandler(sh)
    logger.addHandler(fh)
    return logger


def compute_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def compute_dhash_optional(path: Path, hash_size: int = 8) -> Optional[str]:
    """Calcula dHash apenas se Pillow estiver disponível; nunca aborta a auditoria."""
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return None

    try:
        with Image.open(path) as img:
            gray = img.convert("L").resize((hash_size + 1, hash_size))
            pixels = list(gray.getdata())
            bits = []
            for row in range(hash_size):
                offset = row * (hash_size + 1)
                for col in range(hash_size):
                    bits.append("1" if pixels[offset + col] < pixels[offset + col + 1] else "0")
            return f"{int(''.join(bits), 2):0{(hash_size * hash_size) // 4}x}"
    except Exception:
        return None


def hamming_hex(h1: str, h2: str) -> int:
    return (int(h1, 16) ^ int(h2, 16)).bit_count()


def parse_hierarchy(rel_parts: Tuple[str, ...]) -> Tuple[str, str, str, str]:
    lower_parts = [p.lower() for p in rel_parts]
    source_bucket = rel_parts[0] if rel_parts else "unknown"

    fold = ""
    split = ""
    class_name = "unknown"

    for i, p in enumerate(lower_parts):
        if p.startswith("fold") and p[4:].isdigit():
            fold = rel_parts[i]
        if p in {"train", "valid", "val", "validation", "test"}:
            split = rel_parts[i]

    known_classes = {"chickenpox", "cowpox", "hfmd", "healthy", "measles", "monkeypox", "others"}
    for p in reversed(rel_parts[:-1]):
        if p.lower() in known_classes:
            class_name = p
            break
    if class_name == "unknown" and len(rel_parts) >= 2:
        class_name = rel_parts[-2]

    return source_bucket, fold, split, class_name


def parse_stem_origin(stem: str) -> Tuple[str, bool]:
    m = AUG_SUFFIX_RE.match(stem)
    if m:
        return m.group("base").lower(), True
    return stem.lower(), False


def iter_images(root: Path, exclude_dirs: Iterable[str], logger: logging.Logger) -> List[ImageRecord]:
    excluded = {d.lower() for d in exclude_dirs}
    records: List[ImageRecord] = []
    scanned = 0

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part.lower() in excluded for part in rel_parts[:-1]):
            continue
        if path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue

        scanned += 1
        if scanned % 2500 == 0:
            logger.info("Progresso varredura: %d imagens processadas...", scanned)

        try:
            size_bytes = path.stat().st_size
            sha = compute_sha256(path)
            dhash = compute_dhash_optional(path)
            bucket, fold, split, cls = parse_hierarchy(rel_parts)
            stem_base, is_aug = parse_stem_origin(path.stem)
            records.append(
                ImageRecord(
                    rel_path=str(path.relative_to(root)),
                    abs_path=path,
                    size_bytes=size_bytes,
                    sha256=sha,
                    dhash=dhash,
                    class_name=cls,
                    source_bucket=bucket,
                    fold=fold,
                    split=split,
                    stem_base=stem_base,
                    is_aug_candidate=is_aug,
                )
            )
        except Exception as exc:
            logger.error("Falha ao ler %s: %s", path, exc)

    logger.info("Varredura concluída: %d imagens válidas de %d candidatas.", len(records), scanned)
    return records


def load_known_overlap(overlap_csv: Path, logger: logging.Logger) -> set[str]:
    known: set[str] = set()
    if not overlap_csv.exists():
        logger.warning("Arquivo %s não encontrado; seguindo sem histórico prévio.", overlap_csv)
        return known
    try:
        with overlap_csv.open("r", encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                for val in row.values():
                    if val and any(val.lower().endswith(ext) for ext in IMAGE_EXTENSIONS):
                        known.add(Path(val.strip()).name.lower())
    except Exception as exc:
        logger.error("Erro ao ler %s: %s", overlap_csv, exc)
    return known


def write_csv(path: Path, headers: List[str], rows: List[Dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def run_audit(project_root: Path, out_dir: Path, dhash_threshold: int, logger: logging.Logger) -> None:
    reports_dir = out_dir / "relatorios"
    known_overlap_names = load_known_overlap(project_root / "removed_msldv2_overlap.csv", logger)

    targets = [
        project_root / "Original Images",
        project_root / "Augmented Images",
    ]
    exclude_dirs = {out_dir.name, ".venv", ".git", "__pycache__"}

    all_records: List[ImageRecord] = []
    for t in targets:
        if t.exists():
            logger.info("Auditando diretório: %s", t.relative_to(project_root))
            recs = iter_images(t, exclude_dirs, logger)
            for r in recs:
                all_records.append(
                    ImageRecord(
                        rel_path=str(r.abs_path.relative_to(project_root)),
                        abs_path=r.abs_path,
                        size_bytes=r.size_bytes,
                        sha256=r.sha256,
                        dhash=r.dhash,
                        class_name=r.class_name,
                        source_bucket=r.source_bucket,
                        fold=r.fold,
                        split=r.split,
                        stem_base=r.stem_base,
                        is_aug_candidate=r.is_aug_candidate,
                    )
                )
        else:
            logger.warning("Diretório não encontrado: %s", t)

    # A. Duplicatas exatas (SHA-256)
    by_sha: Dict[str, List[ImageRecord]] = defaultdict(list)
    for r in all_records:
        by_sha[r.sha256].append(r)

    exact_rows: List[Dict[str, object]] = []
    for sha, group in by_sha.items():
        if len(group) > 1:
            classes = sorted({g.class_name for g in group})
            buckets = sorted({g.source_bucket for g in group})
            for g in group:
                exact_rows.append(
                    {
                        "sha256": sha,
                        "ocorrencias": len(group),
                        "arquivo_relativo": g.rel_path,
                        "classe": g.class_name,
                        "classes_no_grupo": "|".join(classes),
                        "origem": g.source_bucket,
                        "origens_no_grupo": "|".join(buckets),
                        "fold": g.fold,
                        "split": g.split,
                        "ja_em_overlap_msldv2_nome": g.abs_path.name.lower() in known_overlap_names,
                    }
                )
    write_csv(
        reports_dir / "duplicatas_exatas.csv",
        [
            "sha256",
            "ocorrencias",
            "arquivo_relativo",
            "classe",
            "classes_no_grupo",
            "origem",
            "origens_no_grupo",
            "fold",
            "split",
            "ja_em_overlap_msldv2_nome",
        ],
        exact_rows,
    )

    # B. Candidatos visuais (dHash dentro do mesmo bucket/classe para evitar O(N^2) explosivo)
    by_bucket_cls: Dict[Tuple[str, str], List[ImageRecord]] = defaultdict(list)
    for r in all_records:
        if r.dhash:
            by_bucket_cls[(r.source_bucket, r.class_name.lower())].append(r)

    visual_rows: List[Dict[str, object]] = []
    for (bucket, cls), group in by_bucket_cls.items():
        if len(group) < 2 or len(group) > 5000:
            continue
        for i in range(len(group)):
            a = group[i]
            for j in range(i + 1, len(group)):
                b = group[j]
                if a.sha256 == b.sha256:
                    continue
                dist = hamming_hex(a.dhash, b.dhash)  # type: ignore[arg-type]
                if dist <= dhash_threshold:
                    visual_rows.append(
                        {
                            "bucket": bucket,
                            "classe": cls,
                            "distancia_hamming": dist,
                            "arquivo_a": a.rel_path,
                            "arquivo_b": b.rel_path,
                            "dhash_a": a.dhash,
                            "dhash_b": b.dhash,
                            "status": "CANDIDATA_REVISAO",
                        }
                    )
    write_csv(
        reports_dir / "candidatos_visuais.csv",
        ["bucket", "classe", "distancia_hamming", "arquivo_a", "arquivo_b", "dhash_a", "dhash_b", "status"],
        visual_rows,
    )

    # C. Relações originais x aumentadas (hipótese por stem_base + evidência de hash)
    by_stem: Dict[Tuple[str, str], List[ImageRecord]] = defaultdict(list)
    for r in all_records:
        by_stem[(r.class_name.lower(), r.stem_base)].append(r)

    aug_rows: List[Dict[str, object]] = []
    for (cls, base), group in by_stem.items():
        if len(group) > 1 and any(g.is_aug_candidate for g in group):
            shas = {g.sha256 for g in group}
            for g in group:
                aug_rows.append(
                    {
                        "classe": cls,
                        "grupo_origem_nome": base,
                        "arquivo_relativo": g.rel_path,
                        "origem": g.source_bucket,
                        "fold": g.fold,
                        "split": g.split,
                        "sha256": g.sha256,
                        "hashes_distintos_no_grupo": len(shas),
                        "evidencia": "NOME_E_HASH_PARCIAL_REVISAR",
                    }
                )
    write_csv(
        reports_dir / "relacoes_originais_aumentadas.csv",
        [
            "classe",
            "grupo_origem_nome",
            "arquivo_relativo",
            "origem",
            "fold",
            "split",
            "sha256",
            "hashes_distintos_no_grupo",
            "evidencia",
        ],
        aug_rows,
    )

    # Fase 3: Vazamento intra-fold (crítico) e inter-fold (informativo)
    by_sha_fold_split: Dict[Tuple[str, str], set[str]] = defaultdict(set)
    for r in all_records:
        if r.fold and r.split:
            by_sha_fold_split[(r.sha256, r.fold)].add(r.split.lower())

    leak_rows: List[Dict[str, object]] = []
    for (sha, fold), splits in by_sha_fold_split.items():
        if len(splits) > 1:
            leak_rows.append(
                {
                    "sha256": sha,
                    "fold": fold,
                    "splits_envolvidos": "|".join(sorted(splits)),
                    "severidade": "CRITICO_INTRA_FOLD",
                }
            )
    write_csv(
        reports_dir / "vazamentos_intra_fold.csv",
        ["sha256", "fold", "splits_envolvidos", "severidade"],
        leak_rows,
    )

    # Manifesto consolidado
    manifest_rows: List[Dict[str, object]] = []
    exact_paths = {str(r["arquivo_relativo"]) for r in exact_rows}
    visual_paths = {str(r["arquivo_a"]) for r in visual_rows} | {str(r["arquivo_b"]) for r in visual_rows}

    for r in all_records:
        if r.rel_path in exact_paths:
            motivo = "DUPLICATA_EXATA_SHA256"
            acao = "REVISAR_EXTRAIR_APOS_AUTORIZACAO"
        elif r.rel_path in visual_paths:
            motivo = "CANDIDATA_VISUAL_DHASH"
            acao = "REVISAO_MANUAL"
        else:
            continue
        manifest_rows.append(
            {
                "arquivo_original": r.abs_path.name,
                "caminho_original": r.rel_path,
                "hash_sha256": r.sha256,
                "classe": r.class_name,
                "fonte": r.source_bucket,
                "fold": r.fold,
                "split": r.split,
                "motivo_classificacao": motivo,
                "acao_recomendada": acao,
            }
        )

    write_csv(
        out_dir / "manifesto_duplicatas.csv",
        [
            "arquivo_original",
            "caminho_original",
            "hash_sha256",
            "classe",
            "fonte",
            "fold",
            "split",
            "motivo_classificacao",
            "acao_recomendada",
        ],
        manifest_rows,
    )

    logger.info(
        "Resumo | Exatas(linhas)=%d | Visuais(pares)=%d | Orig-Aum(linhas)=%d | Vazamento intra-fold=%d",
        len(exact_rows),
        len(visual_rows),
        len(aug_rows),
        len(leak_rows),
    )


def execute_from_manifest(project_root: Path, out_dir: Path, logger: logging.Logger) -> None:
    manifest_path = out_dir / "manifesto_duplicatas.csv"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifesto não encontrado: {manifest_path}")

    dest_root = out_dir / "duplicatas_exatas"
    dest_root.mkdir(parents=True, exist_ok=True)

    with manifest_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("motivo_classificacao") != "DUPLICATA_EXATA_SHA256":
                continue
            src = project_root / row["caminho_original"]
            if not src.exists():
                continue
            dst = dest_root / row["caminho_original"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                logger.warning("Destino já existe, ignorando para não sobrescrever: %s", dst)
                continue
            shutil.move(str(src), str(dst))


def main() -> None:
    parser = argparse.ArgumentParser(description="Auditoria diagnóstica de duplicatas - ZooScan")
    parser.add_argument("--mode", choices=["diagnostico", "executar"], default="diagnostico")
    parser.add_argument("--confirmar-movimentacao", action="store_true")
    parser.add_argument("--dhash-threshold", type=int, default=6)
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent
    out_dir = project_root / "auditoria_duplicatas"
    logger = configure_logging(out_dir / "relatorios" / "auditoria.log")

    if args.mode == "diagnostico":
        run_audit(project_root, out_dir, args.dhash_threshold, logger)
    else:
        if not args.confirmar_movimentacao:
            raise SystemExit("Bloqueado: passe --confirmar-movimentacao após aprovar o manifesto.")
        execute_from_manifest(project_root, out_dir, logger)


if __name__ == "__main__":
    main()