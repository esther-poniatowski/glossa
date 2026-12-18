"""Access to the source files on the local disk."""

from __future__ import annotations

from pathlib import Path

from glossa.errors import FileWriteError


class LocalFilePort:
    """Read source files and write edited output."""

    def __init__(self, base_path: Path) -> None:
        self._base_path = base_path

    def read(self, source_id: str) -> str:
        """Return the text of a source file, decoded as UTF-8.

        Parameters
        ----------
        source_id : str
            Path of the file, absolute or relative to the base folder.

        Returns
        -------
        str
            Text of the file.
        """
        p = Path(source_id)
        path = p if p.is_absolute() else self._base_path / source_id
        return path.read_text(encoding="utf-8")

    def write(self, source_id: str, content: str) -> None:
        """Replace the text of a source file, encoded as UTF-8.

        Parameters
        ----------
        source_id : str
            Path of the file, absolute or relative to the base folder.
        content : str
            Text to write.

        Raises
        ------
        FileWriteError
            If the system refuses the writing.
        """
        p = Path(source_id)
        path = p if p.is_absolute() else self._base_path / source_id
        try:
            path.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise FileWriteError(f"Failed to write {source_id}: {exc}") from exc
