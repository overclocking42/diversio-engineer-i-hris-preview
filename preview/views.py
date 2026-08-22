from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from .csv_parser import CSVParseError, parse_csv
from .hierarchy import direct_report_summaries, find_cycle_members, find_roots
from .validation import (
    merge_validation_errors,
    resolve_manager_relationships,
    validate_and_build_lookup_indexes,
)


def upload(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return render(request, "preview/upload.html")

    uploaded_file = request.FILES.get("file")
    if uploaded_file is None:
        return render(
            request,
            "preview/upload.html",
            {"upload_error": "Please choose a CSV file to upload."},
        )

    try:
        records = parse_csv(uploaded_file.read())
    except CSVParseError as exc:
        return render(
            request,
            "preview/upload.html",
            {"upload_error": str(exc)},
        )

    accepted_employees, identity_errors, employees_by_id, employees_by_email = (
        validate_and_build_lookup_indexes(records)
    )
    manager_links, manager_errors = resolve_manager_relationships(
        accepted_employees,
        employees_by_id,
        employees_by_email,
    )
    validation_errors = merge_validation_errors(identity_errors, manager_errors)

    context = {
        "has_preview": True,
        "total_source_rows": len(records),
        "accepted_employees": accepted_employees,
        "validation_errors": validation_errors,
        "roots": find_roots(accepted_employees, manager_links),
        "manager_summaries": direct_report_summaries(accepted_employees, manager_links),
        "cyclic_employee_ids": find_cycle_members(accepted_employees, manager_links),
    }
    return render(request, "preview/upload.html", context)
