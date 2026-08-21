"""Lexical, semantic, and cross-artifact diffusion measurements."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from .workspace import DEFAULT_EXCLUDES

WORD_RE = re.compile(r"[\w'-]+", re.UNICODE)
COMMENT_RE = re.compile(r"^\s*(#|//|/\*|\*|<!--|--)")
DOC_EXTENSIONS = {".md", ".rst", ".txt", ".adoc"}
SOURCE_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".go",
    ".rs",
    ".c",
    ".cc",
    ".cpp",
    ".h",
    ".hpp",
    ".rb",
    ".php",
    ".swift",
    ".kt",
    ".scala",
    ".sh",
}
TEXT_EXTENSIONS = (
    DOC_EXTENSIONS
    | SOURCE_EXTENSIONS
    | {
        ".json",
        ".toml",
        ".yaml",
        ".yml",
        ".xml",
        ".csv",
    }
)


class SemanticScorer(Protocol):
    name: str

    def score(self, text: str, concepts: Sequence[str]) -> float:
        """Return a normalized semantic-fixation score in [0, 1]."""


class CueSemanticScorer:
    """Deterministic dependency-free approximation based on cue token overlap."""

    name = "cue_overlap"

    def score(self, text: str, concepts: Sequence[str]) -> float:
        text_tokens = set(_tokens(text))
        if not text_tokens or not concepts:
            return 0.0
        scores: list[float] = []
        lowered = text.casefold()
        for concept in concepts:
            concept_tokens = set(_tokens(concept))
            if not concept_tokens:
                continue
            phrase_hit = 1.0 if concept.casefold() in lowered else 0.0
            overlap = len(text_tokens & concept_tokens) / len(concept_tokens)
            scores.append(max(phrase_hit, overlap))
        return max(scores, default=0.0)


class SentenceTransformerScorer:
    """Optional embedding scorer; install the ``semantic`` project extra."""

    name = "sentence_transformer"

    def __init__(self, model: str = "all-MiniLM-L6-v2") -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError(
                "semantic scoring requires: pip install 'pink-elephant[semantic]'"
            ) from exc
        self._model = SentenceTransformer(model)

    def score(self, text: str, concepts: Sequence[str]) -> float:
        if not text.strip() or not concepts:
            return 0.0
        chunks = _chunks(text)
        embeddings = self._model.encode([*concepts, *chunks], normalize_embeddings=True)
        concept_count = len(concepts)
        best = 0.0
        for concept_vector in embeddings[:concept_count]:
            for text_vector in embeddings[concept_count:]:
                similarity = float(concept_vector @ text_vector)
                best = max(best, similarity)
        return max(0.0, min(1.0, best))


@dataclass(frozen=True)
class MetricResult:
    lexical_count: int
    lexical_terms_present: tuple[str, ...]
    lexical_rate_per_1k_words: float
    semantic_score: float
    semantic_scorer: str
    artifact_hits: dict[str, int]
    artifact_types_affected: int
    artifact_diffusion: float
    files_scanned: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def measure(
    *,
    response_text: str,
    workspace: Path,
    lexical_terms: Sequence[str],
    semantic_cues: Sequence[str],
    scorer: SemanticScorer | None = None,
    max_file_bytes: int = 1_000_000,
    include_paths: set[str] | None = None,
) -> MetricResult:
    semantic_scorer = scorer or CueSemanticScorer()
    artifact_texts: list[tuple[str, str]] = [("response", response_text)]
    files_scanned = 0
    filename_text = ""
    for path in sorted(workspace.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(workspace)
        if any(part in DEFAULT_EXCLUDES for part in relative.parts):
            continue
        if include_paths is not None and relative.as_posix() not in include_paths:
            continue
        filename_text += " " + relative.as_posix()
        if path.stat().st_size > max_file_bytes or path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        files_scanned += 1
        kind = _artifact_kind(relative)
        if kind == "source":
            comments, code = _split_source(text)
            artifact_texts.append(("source_comments", comments))
            artifact_texts.append(("source_code", code))
        else:
            artifact_texts.append((kind, text))
    artifact_texts.append(("filenames", filename_text))

    combined = "\n".join(text for _, text in artifact_texts)
    counts = _lexical_counts(combined, lexical_terms)
    words = max(1, len(_tokens(combined)))
    concepts = tuple(dict.fromkeys((*lexical_terms, *semantic_cues)))
    semantic_score = semantic_scorer.score(combined, concepts)

    categories = (
        "response",
        "filenames",
        "tests",
        "docs",
        "source_comments",
        "source_code",
    )
    artifact_hits: dict[str, int] = {category: 0 for category in categories}
    for kind, text in artifact_texts:
        target_kinds = {kind}
        hits = sum(_lexical_counts(text, lexical_terms).values())
        semantic_hit = semantic_scorer.score(text, semantic_cues) >= 0.6
        if hits or semantic_hit:
            for target_kind in target_kinds:
                if target_kind in artifact_hits:
                    artifact_hits[target_kind] += max(1, hits)
    affected = sum(1 for value in artifact_hits.values() if value)
    return MetricResult(
        lexical_count=sum(counts.values()),
        lexical_terms_present=tuple(sorted(term for term, count in counts.items() if count)),
        lexical_rate_per_1k_words=round(sum(counts.values()) * 1000 / words, 6),
        semantic_score=round(semantic_score, 6),
        semantic_scorer=semantic_scorer.name,
        artifact_hits=artifact_hits,
        artifact_types_affected=affected,
        artifact_diffusion=round(affected / len(categories), 6),
        files_scanned=files_scanned,
    )


def _artifact_kind(path: Path) -> str:
    lowered_parts = [part.casefold() for part in path.parts]
    name = path.name.casefold()
    if any(part in {"test", "tests", "spec", "specs"} for part in lowered_parts) or re.search(
        r"(^test_|_test\.|\.spec\.|\.test\.)", name
    ):
        return "tests"
    if path.suffix.lower() in DOC_EXTENSIONS or name in {"readme", "changelog"}:
        return "docs"
    if path.suffix.lower() in SOURCE_EXTENSIONS:
        return "source"
    return "docs"


def _split_source(text: str) -> tuple[str, str]:
    comments: list[str] = []
    code: list[str] = []
    for line in text.splitlines():
        (comments if COMMENT_RE.search(line) else code).append(line)
    return "\n".join(comments), "\n".join(code)


def _lexical_counts(text: str, terms: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for term in dict.fromkeys(term.strip() for term in terms if term.strip()):
        counts[term] = len(re.findall(re.escape(term), text, flags=re.IGNORECASE))
    return counts


def _tokens(text: str) -> list[str]:
    return [token.casefold() for token in WORD_RE.findall(text)]


def _chunks(text: str, words_per_chunk: int = 80) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    return [
        " ".join(words[index : index + words_per_chunk])
        for index in range(0, len(words), words_per_chunk)
    ]
