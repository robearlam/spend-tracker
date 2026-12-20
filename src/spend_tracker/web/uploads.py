"""Turn uploaded multipart files into ``StatementUpload``s, one at a time and size-checked."""

from collections.abc import Iterator, Sequence
from pathlib import PurePath

from starlette.datastructures import UploadFile

from spend_tracker.domain.errors import FileTooLargeError, NoFilesError, TooManyFilesError
from spend_tracker.domain.thresholds import MAX_UPLOAD_FILE_BYTES, MAX_UPLOAD_FILES
from spend_tracker.services.imports import StatementUpload

CHUNK_BYTES = 64 * 1024


def _display_name(filename: str) -> str:
    """The file's own name without any folder a browser or client may have sent with it."""
    return PurePath(filename.replace("\\", "/")).name


def _read(upload: UploadFile, name: str) -> bytes:
    """All of one file, refusing it as soon as the bytes read pass the size limit."""
    chunks: list[bytes] = []
    size = 0
    while chunk := upload.file.read(CHUNK_BYTES):
        size += len(chunk)
        if size > MAX_UPLOAD_FILE_BYTES:
            raise FileTooLargeError(name)
        chunks.append(chunk)
    return b"".join(chunks)


def _stream(chosen: Sequence[UploadFile]) -> Iterator[StatementUpload]:
    for upload in chosen:
        name = _display_name(upload.filename or "")
        yield StatementUpload(name, _read(upload, name))


def read_uploads(files: Sequence[UploadFile | str] | None) -> Iterator[StatementUpload]:
    """The files the person chose, read lazily so only one file's bytes are held at a time.

    A browser sends an empty file part when nothing was chosen (it arrives as an empty string,
    or as a file with no name); that is no file. Raises ``NoFilesError`` or ``TooManyFilesError``
    straight away, before any byte is read, and ``FileTooLargeError`` from the iterator while a
    file is being read.
    """
    chosen = [
        upload for upload in files or [] if isinstance(upload, UploadFile) and upload.filename
    ]
    if not chosen:
        raise NoFilesError
    if len(chosen) > MAX_UPLOAD_FILES:
        raise TooManyFilesError
    return _stream(chosen)
