import tarfile
import warnings
from pathlib import Path


class TarExtractionError(Exception):
    pass


def extract_tars(
    tar_files: list[Path], extraction_directory: Path, allow_overlap: bool
) -> None:
    for tar_file in tar_files:
        with tarfile.open(tar_file, "r:*") as archive:
            for member in archive.getmembers():
                if not member.isfile():
                    continue

                destination = extraction_directory / member.name

                if destination.exists():
                    message = f"File already exists: {destination}"

                    if allow_overlap:
                        warnings.warn(message)
                    else:
                        raise TarExtractionError(message)

            archive.extractall(extraction_directory, filter="data")
