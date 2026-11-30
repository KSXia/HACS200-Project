import csv
import warnings
from collections import Counter
from pathlib import Path

from .extract import SessionData, SessionDataError, extract_session_data


class CsvError(Exception):
    pass


def extract_data_csv_from_extracted_tars(
    extraction_directory: Path, csv_path: Path, overwrite_csv: bool
) -> None:
    if csv_path.exists():
        message = f"File already exists: {csv_path}"
        if overwrite_csv:
            warnings.warn(message)
        else:
            raise CsvError(message)
    if not extraction_directory.is_dir():
        raise CsvError(
            f"Extraction directory does not exist or is not a directory: {extraction_directory}"
        )

    csv_path.parent.mkdir(parents=True, exist_ok=True)

    with csv_path.open("w", newline="") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(
            ["container", "ip", "config", "duration", "commands", "leave_reason"]
        )
        total_leave_reasons = Counter()
        total_session_data_errors = Counter()
        for container in extraction_directory.iterdir():
            if not container.is_dir():
                warnings.warn(f"Expected container to be a directory: {container}")
                continue

            for date in container.iterdir():
                if not date.is_dir():
                    warnings.warn(f"Expected date to be a directory: {date}")
                    continue

                for session_number in date.iterdir():
                    if not session_number.is_dir():
                        warnings.warn(
                            f"Expected session_number to be a directory: {session_number}"
                        )
                        continue

                    config_file = session_number / "config"
                    logins_file = session_number / "logins.txt"
                    mitm_log_file = session_number / "mitm.log"
                    leave_reason_file = session_number / "leave_reason"

                    session_data = extract_session_data(
                        leave_reason_file,
                        mitm_log_file,
                        config_file,
                        logins_file,
                        container.name,
                    )

                    if isinstance(session_data, SessionData):
                        total_leave_reasons[session_data.leave_reason] += 1
                        writer.writerow(
                            [
                                session_data.container_name,
                                session_data.ip,
                                session_data.config,
                                session_data.duration,
                                session_data.num_commands,
                                session_data.leave_reason,
                            ]
                        )

                    elif isinstance(session_data, SessionDataError):
                        total_session_data_errors[session_data.reason] += 1
                    else:
                        raise CsvError("unreachable")

    print(total_leave_reasons)
    print(total_session_data_errors)
