"""Carrega o texto de referência das DCNs a partir da pasta app/dcn."""
from functools import lru_cache

from . import config
from .extractor import extract_text

_SUFFIXES = {".md", ".txt", ".pdf", ".docx"}


def _files():
    return sorted(p for p in config.DCN_DIR.iterdir() if p.suffix.lower() in _SUFFIXES)


@lru_cache(maxsize=1)
def _load(signature: tuple) -> tuple[str, list[str]]:
    chunks: list[str] = []
    for path in _files():
        if path.suffix.lower() in {".md", ".txt"}:
            text = path.read_text(encoding="utf-8")
        else:
            text = extract_text(path.name, path.read_bytes())
        chunks.append(f"=== FONTE: {path.name} ===\n{text}")
    return "\n\n".join(chunks)[: config.MAX_DCN_CHARS], [p.name for p in _files()]


def load_dcn_text() -> tuple[str, list[str]]:
    """Retorna (texto_concatenado, arquivos_usados).

    O resultado fica em cache e é recarregado sozinho quando um arquivo da pasta muda,
    para não reprocessar o PDF oficial da DCN a cada análise.
    """
    files = _files()
    if not files:
        raise RuntimeError(f"Nenhum arquivo de DCN encontrado em {config.DCN_DIR}")
    signature = tuple((p.name, p.stat().st_mtime_ns) for p in files)
    return _load(signature)
