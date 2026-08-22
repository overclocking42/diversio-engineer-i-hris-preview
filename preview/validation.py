"""Identity validation, lookup construction, and manager resolution."""

from collections.abc import Iterable
from typing import TypeAlias

from .csv_parser import EmployeeRecord


ValidationError: TypeAlias = dict[str, int | str | None]


def validate_identities(
    records: Iterable[EmployeeRecord],
) -> tuple[list[EmployeeRecord], list[ValidationError]]:
    
    """Return identity-valid records and row-level identity errors."""

    records = list(records)
    employee_id_counts = _count_nonempty(record.employee_id for record in records)
    email_counts = _count_nonempty(record.email for record in records)

    valid_records: list[EmployeeRecord] = []
    errors: list[ValidationError] = []

    for record in records:
        record_errors: list[ValidationError] = []

        if not record.employee_id:
            record_errors.append(
                _error(record, "missing_employee_id", "employee_id is required.")
            )
        elif employee_id_counts[record.employee_id] > 1:
            record_errors.append(
                _error(
                    record,
                    "duplicate_employee_id",
                    f"employee_id '{record.employee_id}' is duplicated.",
                )
            )

        if not record.email:
            record_errors.append(_error(record, "missing_email", "email is required."))
        elif email_counts[record.email] > 1:
            record_errors.append(
                _error(
                    record,
                    "duplicate_email",
                    f"email '{record.email}' is duplicated.",
                )
            )

        if record_errors:
            errors.extend(record_errors)
        else:
            valid_records.append(record)

    return valid_records, errors


def build_lookup_indexes(
    identity_valid_records: Iterable[EmployeeRecord],
) -> tuple[dict[str, EmployeeRecord], dict[str, EmployeeRecord]]:

    """Build ID and email indexes from identity-valid records only."""

    employees_by_id: dict[str, EmployeeRecord] = {}
    employees_by_email: dict[str, EmployeeRecord] = {}

    for record in identity_valid_records:
        employees_by_id[record.employee_id] = record
        employees_by_email[record.email] = record

    return employees_by_id, employees_by_email


def validate_and_build_lookup_indexes(
    records: Iterable[EmployeeRecord],
) -> tuple[
    list[EmployeeRecord],
    list[ValidationError],
    dict[str, EmployeeRecord],
    dict[str, EmployeeRecord],
]:

    """Validate identities and build indexes for the accepted records."""

    identity_valid_records, errors = validate_identities(records)
    employees_by_id, employees_by_email = build_lookup_indexes(identity_valid_records)
    return identity_valid_records, errors, employees_by_id, employees_by_email


def resolve_manager_relationships(
    identity_valid_records: Iterable[EmployeeRecord],
    employees_by_id: dict[str, EmployeeRecord],
    employees_by_email: dict[str, EmployeeRecord],
) -> tuple[dict[str, str], list[ValidationError]]:

    """Resolve valid manager links and manager errors."""

    relationships: dict[str, str] = {}
    errors: list[ValidationError] = []

    for record in identity_valid_records:
        if not record.manager_id and not record.manager_email:
            continue

        manager: EmployeeRecord | None
        if record.manager_id and record.manager_email:
            manager_by_id = employees_by_id.get(record.manager_id)
            manager_by_email = employees_by_email.get(record.manager_email)

            if manager_by_id is None or manager_by_email is None:
                errors.append(
                    _error(
                        record,
                        "manager_not_found",
                        "Both manager references must resolve to an accepted employee.",
                    )
                )
                continue
            if manager_by_id.employee_id != manager_by_email.employee_id:
                errors.append(
                    _error(
                        record,
                        "manager_reference_conflict",
                        "manager_id and manager_email refer to different employees.",
                    )
                )
                continue
            manager = manager_by_id
        elif record.manager_id:
            manager = employees_by_id.get(record.manager_id)
            if manager is None:
                errors.append(
                    _error(
                        record,
                        "manager_not_found",
                        f"Manager employee_id '{record.manager_id}' was not found.",
                    )
                )
                continue
        else:
            manager = employees_by_email.get(record.manager_email)
            if manager is None:
                errors.append(
                    _error(
                        record,
                        "manager_not_found",
                        f"Manager email '{record.manager_email}' was not found.",
                    )
                )
                continue

        if manager.employee_id == record.employee_id:
            errors.append(
                _error(
                    record,
                    "self_management",
                    "An employee cannot manage themselves.",
                )
            )
            continue

        relationships[record.employee_id] = manager.employee_id

    return relationships, errors


def merge_validation_errors(
    first_errors: Iterable[ValidationError],
    second_errors: Iterable[ValidationError],
) -> list[ValidationError]:
    """Merge two source-ordered error lists without sorting."""
    first_errors = list(first_errors)
    second_errors = list(second_errors)
    merged: list[ValidationError] = []
    first_index = 0
    second_index = 0

    while first_index < len(first_errors) and second_index < len(second_errors):
        first_row = first_errors[first_index]["source_row_number"]
        second_row = second_errors[second_index]["source_row_number"]
        if first_row <= second_row:
            merged.append(first_errors[first_index])
            first_index += 1
        else:
            merged.append(second_errors[second_index])
            second_index += 1

    merged.extend(first_errors[first_index:])
    merged.extend(second_errors[second_index:])
    return merged


def _count_nonempty(values: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        if value:
            counts[value] = counts.get(value, 0) + 1
    return counts


def _error(
    record: EmployeeRecord,
    code: str,
    message: str,
) -> ValidationError:
    return {
        "source_row_number": record.source_row_number,
        "employee_id": record.employee_id or None,
        "code": code,
        "message": message,
    }
