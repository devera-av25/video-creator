from __future__ import annotations

import mimetypes
import logging
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from agentic_video_generator.models import ReferenceSpec, ResolvedReference

logger = logging.getLogger(__name__)


class ReferenceResolutionError(RuntimeError):
    """Raised when a declared reference cannot be resolved."""


class ReferenceResolver:
    def __init__(self, cache_dir: Path, http_timeout_seconds: int) -> None:
        self.cache_dir = cache_dir
        self.http_timeout_seconds = http_timeout_seconds

    def resolve(self, item_id: str, references: list[ReferenceSpec], input_root: Path) -> list[ResolvedReference]:
        resolved: list[ResolvedReference] = []
        for reference in references:
            resolved.append(self._resolve_one(item_id=item_id, reference=reference, input_root=input_root))
        return resolved

    def resolve_optional(self, item_id: str, references: list[ReferenceSpec], input_root: Path) -> list[ResolvedReference]:
        resolved: list[ResolvedReference] = []
        for reference in references:
            try:
                resolved.append(self._resolve_one(item_id=item_id, reference=reference, input_root=input_root))
            except ReferenceResolutionError as error:
                logger.warning(
                    "Skipping unresolved optional reference '%s' for item %s: %s",
                    reference.name,
                    item_id,
                    error,
                )
        return resolved

    def _resolve_one(self, item_id: str, reference: ReferenceSpec, input_root: Path) -> ResolvedReference:
        local_candidate = self._local_candidate(reference.local_path, input_root)
        if local_candidate and local_candidate.exists():
            return ResolvedReference(
                name=reference.name,
                path=local_candidate,
                source="local",
                local_path=reference.local_path,
                remote_url=reference.remote_url,
                mime_type=reference.mime_type or mimetypes.guess_type(local_candidate.name)[0],
            )

        if reference.remote_url:
            cache_path = self._cache_path(item_id=item_id, reference=reference)
            if not cache_path.exists():
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                self._download(reference.remote_url, cache_path)
            return ResolvedReference(
                name=reference.name,
                path=cache_path,
                source="remote_cache",
                local_path=reference.local_path,
                remote_url=reference.remote_url,
                mime_type=reference.mime_type or mimetypes.guess_type(cache_path.name)[0],
            )

        raise ReferenceResolutionError(
            f"Reference '{reference.name}' could not be resolved: local file missing and no remote_url fallback provided."
        )

    def _local_candidate(self, local_path: str | None, input_root: Path) -> Path | None:
        if not local_path:
            return None
        candidate = Path(local_path)
        return candidate if candidate.is_absolute() else input_root / candidate

    def _cache_path(self, item_id: str, reference: ReferenceSpec) -> Path:
        suffix = self._derive_suffix(reference)
        return self.cache_dir / item_id / f"{reference.name}{suffix}"

    def _derive_suffix(self, reference: ReferenceSpec) -> str:
        if reference.local_path:
            local_suffix = Path(reference.local_path).suffix
            if local_suffix:
                return local_suffix
        if reference.remote_url:
            remote_path = Path(urlparse(reference.remote_url).path)
            if remote_path.suffix:
                return remote_path.suffix
        if reference.mime_type:
            guessed = mimetypes.guess_extension(reference.mime_type)
            if guessed:
                return guessed
        return ".bin"

    def _download(self, remote_url: str, destination: Path) -> None:
        request = Request(remote_url, headers={"User-Agent": "agentic-video-generator/0.1.0"})
        try:
            with urlopen(request, timeout=self.http_timeout_seconds) as response:
                destination.write_bytes(response.read())
        except Exception as error:  # pragma: no cover - exercised via raised domain error in real runs
            raise ReferenceResolutionError(f"Failed to download remote reference '{remote_url}': {error}") from error
