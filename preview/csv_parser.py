"""CSV decoding, structure validation, normalization, and row tracking."""

import csv
from dataclasses import dataclass
from io import StringIO


REQUIRED_HEADERS = (
    "employee_id",
    "employee_name",
    "email",
    "manager_id",
    "manager_email",
    "department",
)


class CSVParseError(ValueError):
    """Raised when an upload cannot be parsed as the required CSV format."""


@dataclass(frozen=True)
class EmployeeRecord:
    source_row_number: int
    employee_id: str
    employee_name: str
    email: str
    manager_id: str
    manager_email: str
    department: str


def parse_csv(upload: bytes) -> list[EmployeeRecord]:
    """Parse and normalize an HRIS CSV upload in source order."""
    try:
        text = upload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CSVParseError("The upload is not valid UTF-8 text.") from exc

    reader = csv.reader(StringIO(text, newline=""), strict=True)

    try:
        headers = next(reader)
    except StopIteration as exc:
        raise CSVParseError("The upload is empty; a header row is required.") from exc
    except csv.Error as exc:
        raise CSVParseError(f"Malformed CSV header: {exc}") from exc

    column_indexes = _validate_headers(headers)
    records: list[EmployeeRecord] = []
    source_row_number = 2

    try:
        for source_row_number, row in enumerate(reader, start=2):
            if len(row) != len(REQUIRED_HEADERS):
                raise CSVParseError(
                    f"Source row {source_row_number} has {len(row)} columns; "
                    f"expected {len(REQUIRED_HEADERS)}."
                )

            values = [value.strip() for value in row]
            records.append(
                EmployeeRecord(
                    source_row_number=source_row_number,
                    employee_id=values[column_indexes["employee_id"]],
                    employee_name=values[column_indexes["employee_name"]],
                    email=values[column_indexes["email"]].lower(),
                    manager_id=values[column_indexes["manager_id"]],
                    manager_email=values[column_indexes["manager_email"]].lower(),
                    department=values[column_indexes["department"]],
                )
            )
    except csv.Error as exc:
        raise CSVParseError(
            f"Malformed CSV near source row {source_row_number}."
        ) from exc

    return records


def _validate_headers(headers: list[str]) -> dict[str, int]:
    normalized_headers = [header.strip() for header in headers]

    if len(set(normalized_headers)) != len(normalized_headers):
        raise CSVParseError("The CSV header contains duplicate column names.")

    missing_headers = [
        header for header in REQUIRED_HEADERS if header not in normalized_headers
    ]
    unexpected_headers = [
        header for header in normalized_headers if header not in REQUIRED_HEADERS
    ]

    if missing_headers or unexpected_headers:
        details: list[str] = []
        if missing_headers:
            details.append(f"missing: {', '.join(missing_headers)}")
        if unexpected_headers:
            details.append(f"unexpected: {', '.join(unexpected_headers)}")
        raise CSVParseError("Invalid CSV headers (" + "; ".join(details) + ").")

    return {header: normalized_headers.index(header) for header in REQUIRED_HEADERS}
