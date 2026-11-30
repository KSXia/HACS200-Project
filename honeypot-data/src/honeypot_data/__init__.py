import argparse
import shutil
import sys
import warnings
from pathlib import Path

from .analyze import analyze_csv_data
from .csv import extract_data_csv_from_extracted_tars
from .tar import extract_tars


def main() -> None:
    warnings.simplefilter("always")

    parser = argparse.ArgumentParser(
        prog="honeypot-data",
        description="Honeypot Data CLI",
    )

    parser.add_argument(
        "--tar",
        action="store_true",
        help="extract TAR files into --extracted-directory",
    )
    parser.add_argument(
        "--extracted-directory",
        "-t",
        type=Path,
        default=Path.cwd() / "data",
        help="the directory to extract the tar(s) into",
    )
    parser.add_argument(
        "--csv",
        action="store_true",
        help="extract data from --extracted-directory into --csv-file",
    )
    parser.add_argument(
        "--csv-file",
        "-v",
        type=Path,
        default=Path.cwd() / "data.csv",
        help="the path of the csv to be created or to be analyzed",
    )
    parser.add_argument(
        "--analyze",
        action="store_true",
        help="analyze --csv-file and output results to --analysis-directory",
    )
    parser.add_argument(
        "--analysis-directory",
        "-a",
        type=Path,
        default=Path.cwd(),
        help="the directory to output analysis files",
    )
    parser.add_argument("tar_files", nargs="*", type=Path, help="TAR files to extract")
    parser.add_argument(
        "--allow-extraction-overlap",
        action="store_true",
        help="allow files from TAR archives to overlap, overwriting them",
    )
    parser.add_argument(
        "--keep-extraction-directory",
        action="store_true",
        help="keep the extraction directory instead of deleting it",
    )
    parser.add_argument(
        "--overwrite-csv",
        action="store_true",
        help="overwrite the csv if it exists",
    )

    args = parser.parse_args()

    if len(sys.argv) == 1:
        parser.print_help()
        return

    if not args.tar and args.tar_files:
        parser.error("TAR files can only be specified when --tar is used")

    if args.tar and not args.tar_files:
        args.tar_files = sorted(
            list(Path.cwd().glob("*.tar")) + list(Path.cwd().glob("*.tar.gz"))
        )

    if args.tar:
        if not args.tar_files:
            parser.error(f"No TAR files found to extract in {Path.cwd()}")

        extract_tars(
            args.tar_files, args.extracted_directory, args.allow_extraction_overlap
        )

    if args.csv:
        extract_data_csv_from_extracted_tars(
            args.extracted_directory, args.csv_file, args.overwrite_csv
        )

    if args.analyze:
        analyze_csv_data(args.csv_file, args.analysis_directory)

    if (
        args.tar
        and not args.keep_extraction_directory
        and args.extracted_directory.exists()
    ):
        shutil.rmtree(args.extracted_directory)
