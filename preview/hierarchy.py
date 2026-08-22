"""Root, direct-report, and reporting-cycle analysis."""

from collections.abc import Iterable

from .csv_parser import EmployeeRecord


def find_roots(
    accepted_employees: Iterable[EmployeeRecord],
    manager_links: dict[str, str],
) -> list[EmployeeRecord]:
    
    """Return accepted employees with blank manager fields and no link."""

    return [
        employee
        for employee in accepted_employees
        if not employee.manager_id
        and not employee.manager_email
        and employee.employee_id not in manager_links
    ]


def direct_report_summaries(
    accepted_employees: Iterable[EmployeeRecord],
    manager_links: dict[str, str],
) -> list[dict[str, str | int]]:
    
    """Return managers with at least one valid direct report."""

    accepted_employees = list(accepted_employees)
    accepted_ids = {employee.employee_id for employee in accepted_employees}
    direct_report_counts: dict[str, int] = {}

    for report_id, manager_id in manager_links.items():
        if report_id in accepted_ids and manager_id in accepted_ids:
            direct_report_counts[manager_id] = (
                direct_report_counts.get(manager_id, 0) + 1
            )

    summaries: list[dict[str, str | int]] = []
    for employee in accepted_employees:
        count = direct_report_counts.get(employee.employee_id, 0)
        if count:
            summaries.append(
                {
                    "employee_id": employee.employee_id,
                    "employee_name": employee.employee_name,
                    "direct_report_count": count,
                }
            )

    return summaries


def find_cycle_members(
    accepted_employees: Iterable[EmployeeRecord],
    manager_links: dict[str, str],
) -> list[str]:
    """Return only employees that belong to a reporting cycle."""
    accepted_employees = list(accepted_employees)
    accepted_ids = {employee.employee_id for employee in accepted_employees}
    links = {
        report_id: manager_id
        for report_id, manager_id in manager_links.items()
        if report_id in accepted_ids and manager_id in accepted_ids
    }

    unvisited = 0
    visiting = 1
    done = 2
    state: dict[str, int] = {}
    cycle_members: set[str] = set()

    for employee in accepted_employees:
        start_id = employee.employee_id
        if state.get(start_id, unvisited) != unvisited:
            continue

        path: list[str] = []
        path_positions: dict[str, int] = {}
        current_id: str | None = start_id

        while current_id is not None and state.get(current_id, unvisited) == unvisited:
            state[current_id] = visiting
            path_positions[current_id] = len(path)
            path.append(current_id)
            current_id = links.get(current_id)

        if current_id is not None and current_id in path_positions:
            cycle_start = path_positions[current_id]
            cycle_members.update(path[cycle_start:])

        for employee_id in path:
            state[employee_id] = done

    return [
        employee.employee_id
        for employee in accepted_employees
        if employee.employee_id in cycle_members
    ]
