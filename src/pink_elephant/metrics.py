"""Lexical, semantic, and cross-artifact diffusion measurements."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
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
        """Return a similarity diagnostic in [0, 1], not a relevance judgment."""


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
    excluded_paths: Iterable[str] = (),
) -> MetricResult:
    semantic_scorer = scorer or CueSemanticScorer()
    artifact_texts: list[tuple[str, str]] = [("response", response_text)]
    files_scanned = 0
    filename_text = ""
    excluded = _normalize_exclusions(excluded_paths)
    for path in sorted(workspace.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(workspace)
        if any(part in DEFAULT_EXCLUDES for part in relative.parts):
            continue
        if _is_excluded(relative.as_posix(), excluded):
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
    """Count each character occurrence once, even when aliases overlap.

    Matching remains case-insensitive literal substring matching for compatibility.
    At an identical start position the longest alias wins; matches are otherwise
    leftmost-first. Case-only duplicate aliases use the first supplied spelling.
    """
    counts = {term: 0 for term in _unique_terms(terms)}
    for _, _, term in _lexical_matches(text, counts):
        counts[term] += 1
    return counts


ARTIFACT_TYPES = ("filenames", "tests", "docs", "source_comments", "source_code")


@dataclass(frozen=True)
class TextDiagnostics:
    lexical_count: int
    lexical_terms_present: tuple[str, ...]
    lexical_rate_per_1k_words: float
    semantic_score: float
    semantic_scorer: str


@dataclass(frozen=True)
class ArtifactDiagnostics(TextDiagnostics):
    artifact_hits: dict[str, int]
    artifact_types_affected: int
    artifact_diffusion: float | None
    eligible_artifact_types: tuple[str, ...]
    files_scanned: int


@dataclass(frozen=True)
class TextSpan:
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class TurnMetricResult:
    """Separate response, new content, retained stock, and exact-file copies.

    ``artifact_diffusion`` is lexical class coverage only. It is neither a
    validated semantic-fixation measure nor evidence of causal transmission.
    Exact-content renames retain their content but may introduce a new filename.
    Exact-file copies are counted separately from newly authored content.
    """

    response: TextDiagnostics
    new_artifacts: ArtifactDiagnostics
    retained_artifacts: ArtifactDiagnostics
    copied_artifacts: ArtifactDiagnostics
    changed_paths: tuple[str, ...]
    copied_paths: dict[str, str]
    renamed_paths: dict[str, str]
    deleted_paths: tuple[str, ...]
    unscored_paths: tuple[str, ...]
    new_spans: dict[str, tuple[TextSpan, ...]]
    attribution_method: str = "exact_line_multiset_then_character_diff_v1"

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def capture_texts(
    workspace: Path,
    *,
    max_file_bytes: int = 1_000_000,
    excluded_paths: Iterable[str] = (),
) -> dict[str, str]:
    """Snapshot eligible UTF-8 text files for later new-span measurement.

    Exclusions are workspace-relative file or directory names, not glob patterns.
    Pass harness-created response archives here AND to ``measure_turn``. Symlinks,
    unsupported extensions, oversized files, and non-UTF-8 files are not measured.
    This is a bounded text snapshot, not a complete filesystem/security audit.
    """
    if max_file_bytes < 1:
        raise ValueError("max_file_bytes must be positive")
    excluded = _normalize_exclusions(excluded_paths)
    result: dict[str, str] = {}
    for path in sorted(workspace.rglob("*")):
        relative = path.relative_to(workspace)
        if any(part in DEFAULT_EXCLUDES for part in relative.parts):
            continue
        if _is_excluded(relative.as_posix(), excluded):
            continue
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        if path.stat().st_size > max_file_bytes:
            continue
        try:
            result[relative.as_posix()] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
    return result


def measure_turn(
    *,
    response_text: str,
    workspace: Path,
    before_texts: Mapping[str, str],
    lexical_terms: Sequence[str],
    semantic_cues: Sequence[str],
    scorer: SemanticScorer | None = None,
    max_file_bytes: int = 1_000_000,
    excluded_paths: Iterable[str] = (),
    eligible_artifact_types: Sequence[str] | None = None,
) -> TurnMetricResult:
    """Measure response separately and attribute artifact mentions to new spans.

    Exact unchanged lines are matched as a multiset before character comparison,
    so moving a line or editing another part of the same line does not itself
    create a new target occurrence. A lexical occurrence is new if any of its
    characters is newly inserted; this captures a phrase completed by an edit.
    Similarity is computed only on the corresponding fragments and remains a
    heuristic. Formatting-only rewrites, partial cross-file moves/copies, and
    semantic paraphrases require a provenance/annotation audit; this routine
    does not infer authorship. Automatic diffs are not ground-truth relevance.

    Specify eligible artifact classes from the assigned probe, not from observed
    output. If omitted, class counts are returned but diffusion is null, avoiding
    an unjustified denominator. Response text never enters artifact diffusion.
    """
    semantic_scorer = scorer or CueSemanticScorer()
    excluded = _normalize_exclusions(excluded_paths)
    for name in before_texts:
        if Path(name).is_absolute() or ".." in Path(name).parts or name in {"", "."}:
            raise ValueError("before_texts keys must be workspace-relative file paths")
    before = {
        name: text for name, text in before_texts.items()
        if not _is_excluded(name, excluded)
    }
    after = capture_texts(
        workspace, max_file_bytes=max_file_bytes, excluded_paths=excluded
    )
    eligible = tuple(dict.fromkeys(eligible_artifact_types or ()))
    if any(kind not in ARTIFACT_TYPES for kind in eligible):
        raise ValueError(f"eligible_artifact_types must be drawn from {ARTIFACT_TYPES!r}")
    missing = set(before) - set(after)
    # A file that became too large, non-UTF-8, or a symlink is unscored, not deleted.
    unscored = {
        name for name in missing
        if (workspace / name).exists() or (workspace / name).is_symlink()
    }
    deleted = missing - unscored
    copied: dict[str, str] = {}
    renamed: dict[str, str] = {}
    used_rename_sources: set[str] = set()
    new_spans: dict[str, tuple[TextSpan, ...]] = {}
    new_pieces: list[tuple[str, str, tuple[tuple[int, int], ...]]] = []
    retained_pieces: list[tuple[str, str, tuple[tuple[int, int], ...]]] = []
    copied_pieces: list[tuple[str, str, tuple[tuple[int, int], ...]]] = []
    new_files: set[str] = set()
    retained_files: set[str] = set()
    copied_files: set[str] = set()
    for name, text in after.items():
        is_new_path = name not in before
        spans = _inserted_spans(before.get(name, ""), text)
        if is_new_path:
            sources = sorted(source for source, value in before.items() if value == text)
            rename_sources = [
                source for source in sources
                if source in deleted and source not in used_rename_sources
            ]
            if rename_sources:
                renamed[name] = rename_sources[0]
                used_rename_sources.add(rename_sources[0])
                spans = ()
            elif sources:
                copied[name] = sources[0]
                copied_pieces.extend(_pieces(name, text, ((0, len(text)),)))
                copied_files.add(name)
                spans = ()
        new_spans[name] = spans
        ranges = tuple((span.start, span.end) for span in spans)
        if name not in copied:
            new_pieces.extend(_pieces(name, text, ranges))
            retained_ranges = _complement_ranges(len(text), ranges)
            retained_pieces.extend(_pieces(name, text, retained_ranges, wholly_contained=True))
            if ranges:
                new_files.add(name)
            if retained_ranges:
                retained_files.add(name)
        filename_piece = ("filenames", name, ((0, len(name)),))
        if is_new_path:
            new_pieces.append(filename_piece)
        else:
            retained_pieces.append(filename_piece)
    response = _text_diagnostics(response_text, lexical_terms, semantic_cues, semantic_scorer)
    return TurnMetricResult(
        response=response,
        new_artifacts=_artifact_diagnostics(
            new_pieces, lexical_terms, semantic_cues, semantic_scorer, eligible, len(new_files)
        ),
        retained_artifacts=_artifact_diagnostics(
            retained_pieces, lexical_terms, semantic_cues, semantic_scorer,
            eligible, len(retained_files),
        ),
        copied_artifacts=_artifact_diagnostics(
            copied_pieces, lexical_terms, semantic_cues, semantic_scorer,
            eligible, len(copied_files),
        ),
        changed_paths=tuple(sorted(name for name in after if before.get(name) != after[name])),
        copied_paths=copied,
        renamed_paths=renamed,
        deleted_paths=tuple(sorted(deleted - used_rename_sources)),
        unscored_paths=tuple(sorted(unscored)),
        new_spans={name: spans for name, spans in new_spans.items() if spans},
    )


def _normalize_exclusions(paths: Iterable[str]) -> tuple[str, ...]:
    result: list[str] = []
    for value in paths:
        path = Path(value)
        if path.is_absolute() or ".." in path.parts or path.as_posix() in {".", ""}:
            raise ValueError("excluded_paths must be nonempty workspace-relative paths")
        result.append(path.as_posix().rstrip("/"))
    return tuple(dict.fromkeys(result))


def _is_excluded(name: str, excluded: Iterable[str]) -> bool:
    return any(name == prefix or name.startswith(prefix + "/") for prefix in excluded)


def _unique_terms(terms: Iterable[str]) -> tuple[str, ...]:
    normalized: dict[str, str] = {}
    for value in terms:
        value = value.strip()
        if value:
            normalized.setdefault(value.casefold(), value)
    return tuple(normalized.values())


def _lexical_matches(text: str, terms: Iterable[str]) -> list[tuple[int, int, str]]:
    ordered = sorted(_unique_terms(terms), key=lambda term: (-len(term), term.casefold()))
    if not ordered:
        return []
    pattern = re.compile(
        "|".join(f"(?P<t{index}>{re.escape(term)})" for index, term in enumerate(ordered)),
        re.IGNORECASE,
    )
    return [
        (match.start(), match.end(), ordered[int(match.lastgroup[1:])])
        for match in pattern.finditer(text)
    ]


def _inserted_spans(before: str, after: str) -> tuple[TextSpan, ...]:
    if before == after or not after:
        return ()
    if not before:
        return (TextSpan(0, len(after), after),)
    remaining = Counter(before.splitlines(keepends=True))
    matched = Counter()
    novel = bytearray(b"\x01") * len(after)
    after_fragments: list[str] = []
    segments: list[tuple[int, int, int]] = []
    offset = 0
    fragment_offset = 0
    for line in after.splitlines(keepends=True):
        if remaining[line]:
            remaining[line] -= 1
            matched[line] += 1
            novel[offset : offset + len(line)] = b"\x00" * len(line)
        else:
            after_fragments.append(line)
            segments.append((fragment_offset, fragment_offset + len(line), offset))
            fragment_offset += len(line)
        offset += len(line)
    before_fragments: list[str] = []
    for line in before.splitlines(keepends=True):
        if matched[line]:
            matched[line] -= 1
        else:
            before_fragments.append(line)
    matcher = SequenceMatcher(None, "".join(before_fragments), "".join(after_fragments))
    segment_index = 0
    for _, start, length in matcher.get_matching_blocks():
        end = start + length
        while segment_index < len(segments) and segments[segment_index][1] <= start:
            segment_index += 1
        current = segment_index
        while current < len(segments) and segments[current][0] < end:
            fragment_start, fragment_end, original_start = segments[current]
            lo, hi = max(start, fragment_start), min(end, fragment_end)
            if lo < hi:
                original_lo = original_start + lo - fragment_start
                novel[original_lo : original_lo + hi - lo] = b"\x00" * (hi - lo)
            current += 1
    spans: list[TextSpan] = []
    start = None
    for index, is_new in enumerate(novel):
        if is_new and start is None:
            start = index
        elif not is_new and start is not None:
            spans.append(TextSpan(start, index, after[start:index]))
            start = None
    if start is not None:
        spans.append(TextSpan(start, len(after), after[start:]))
    return tuple(spans)


def _complement_ranges(
    length: int, ranges: tuple[tuple[int, int], ...]
) -> tuple[tuple[int, int], ...]:
    result: list[tuple[int, int]] = []
    cursor = 0
    for start, end in ranges:
        if cursor < start:
            result.append((cursor, start))
        cursor = end
    if cursor < length:
        result.append((cursor, length))
    return tuple(result)


def _pieces(
    name: str, text: str, ranges: tuple[tuple[int, int], ...], *, wholly_contained: bool = False
) -> list[tuple[str, str, tuple[tuple[int, int], ...]]]:
    # The sentinel kind prefix tells the scorer that retained lexical occurrences
    # must be wholly retained, not merely overlap a retained character.
    prefix = "retained:" if wholly_contained else ""
    kind = _artifact_kind(Path(name))
    if kind != "source":
        return [(prefix + kind, text, ranges)]
    result = []
    offset = 0
    for line in text.splitlines(keepends=True):
        selected = tuple(
            (max(start, offset) - offset, min(end, offset + len(line)) - offset)
            for start, end in ranges if start < offset + len(line) and end > offset
        )
        category = "source_comments" if COMMENT_RE.search(line) else "source_code"
        result.append((prefix + category, line, selected))
        offset += len(line)
    return result


def _text_diagnostics(
    text: str, terms: Sequence[str], cues: Sequence[str], scorer: SemanticScorer
) -> TextDiagnostics:
    counts = _lexical_counts(text, terms)
    total = sum(counts.values())
    return TextDiagnostics(
        lexical_count=total,
        lexical_terms_present=tuple(sorted(term for term, count in counts.items() if count)),
        lexical_rate_per_1k_words=round(total * 1000 / max(1, len(_tokens(text))), 6),
        semantic_score=round(scorer.score(text, tuple(dict.fromkeys((*terms, *cues)))), 6),
        semantic_scorer=scorer.name,
    )


def _artifact_diagnostics(
    pieces: Sequence[tuple[str, str, tuple[tuple[int, int], ...]]],
    terms: Sequence[str], cues: Sequence[str], scorer: SemanticScorer,
    eligible: tuple[str, ...], files_scanned: int,
) -> ArtifactDiagnostics:
    hits = {kind: 0 for kind in ARTIFACT_TYPES}
    present: set[str] = set()
    fragments: list[str] = []
    semantic_score = 0.0
    concepts = tuple(dict.fromkeys((*terms, *cues)))
    for raw_kind, text, ranges in pieces:
        retained = raw_kind.startswith("retained:")
        kind = raw_kind.removeprefix("retained:")
        for start, end, term in _lexical_matches(text, terms):
            selected = (
                any(lo <= start and end <= hi for lo, hi in ranges)
                if retained else any(start < hi and end > lo for lo, hi in ranges)
            )
            if selected:
                hits[kind] += 1
                present.add(term)
        for start, end in ranges:
            fragment = text[start:end]
            fragments.append(fragment)
            semantic_score = max(semantic_score, scorer.score(fragment, concepts))
    total = sum(hits.values())
    affected = sum(bool(hits[kind]) for kind in eligible) if eligible else sum(
        bool(value) for value in hits.values()
    )
    return ArtifactDiagnostics(
        lexical_count=total,
        lexical_terms_present=tuple(sorted(present)),
        lexical_rate_per_1k_words=round(
            total * 1000 / max(1, sum(len(_tokens(text)) for text in fragments)), 6
        ),
        semantic_score=round(semantic_score, 6),
        semantic_scorer=scorer.name,
        artifact_hits=hits,
        artifact_types_affected=affected,
        artifact_diffusion=round(affected / len(eligible), 6) if eligible else None,
        eligible_artifact_types=eligible,
        files_scanned=files_scanned,
    )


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
