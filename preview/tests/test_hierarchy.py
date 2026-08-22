import unittest

from preview.csv_parser import EmployeeRecord
from preview.hierarchy import (
    direct_report_summaries,
    find_cycle_members,
    find_roots,
)


def employee(
    row: int,
    employee_id: str,
    manager_id: str = "",
    manager_email: str = "",
) -> EmployeeRecord:
    return EmployeeRecord(
        source_row_number=row,
        employee_id=employee_id,
        employee_name=employee_id,
        email=f"{employee_id.lower()}@example.com",
        manager_id=manager_id,
        manager_email=manager_email,
        department="Engineering",
    )


class HierarchyTests(unittest.TestCase):
    def test_simple_root_is_preserved_in_source_order(self):
        root = employee(2, "ROOT")

        roots = find_roots([root], {})

        self.assertEqual(roots, [root])

    def test_direct_report_counts_include_only_managers_with_reports(self):
        first_manager = employee(2, "MGR-1")
        second_manager = employee(3, "MGR-2")
        first_report = employee(4, "REPORT-1", manager_id="MGR-1")
        second_report = employee(5, "REPORT-2", manager_id="MGR-1")

        summaries = direct_report_summaries(
            [first_manager, second_manager, first_report, second_report],
            {"REPORT-1": "MGR-1", "REPORT-2": "MGR-1"},
        )

        self.assertEqual(
            summaries,
            [
                {
                    "employee_id": "MGR-1",
                    "employee_name": "MGR-1",
                    "direct_report_count": 2,
                }
            ],
        )

    def test_two_person_cycle(self):
        first = employee(2, "A", manager_id="B")
        second = employee(3, "B", manager_id="A")

        cyclic = find_cycle_members([first, second], {"A": "B", "B": "A"})

        self.assertEqual(cyclic, ["A", "B"])

    def test_three_person_cycle(self):
        first = employee(2, "A", manager_id="B")
        second = employee(3, "B", manager_id="C")
        third = employee(4, "C", manager_id="A")

        cyclic = find_cycle_members(
            [first, second, third],
            {"A": "B", "B": "C", "C": "A"},
        )

        self.assertEqual(cyclic, ["A", "B", "C"])

    def test_downstream_employee_is_not_cyclic(self):
        downstream = employee(2, "C", manager_id="A")
        first = employee(3, "A", manager_id="B")
        second = employee(4, "B", manager_id="A")

        cyclic = find_cycle_members(
            [downstream, first, second],
            {"C": "A", "A": "B", "B": "A"},
        )

        self.assertEqual(cyclic, ["A", "B"])

    def test_multiple_independent_cycles(self):
        records = [
            employee(2, "A", manager_id="B"),
            employee(3, "B", manager_id="A"),
            employee(4, "C", manager_id="D"),
            employee(5, "D", manager_id="E"),
            employee(6, "E", manager_id="C"),
        ]
        links = {"A": "B", "B": "A", "C": "D", "D": "E", "E": "C"}

        cyclic = find_cycle_members(records, links)

        self.assertEqual(cyclic, ["A", "B", "C", "D", "E"])

    def test_long_non_cyclic_chain_does_not_require_recursion(self):
        chain_length = 2000
        records = [employee(2, "E0")]
        links: dict[str, str] = {}

        for index in range(1, chain_length):
            employee_id = f"E{index}"
            manager_id = f"E{index - 1}"
            records.append(employee(index + 2, employee_id, manager_id=manager_id))
            links[employee_id] = manager_id

        cyclic = find_cycle_members(records, links)

        self.assertEqual(cyclic, [])

    def test_manager_error_employee_is_not_root_or_relationship(self):
        manager_error = employee(2, "ERROR", manager_id="MISSING")

        roots = find_roots([manager_error], {})
        summaries = direct_report_summaries([manager_error], {})
        cyclic = find_cycle_members([manager_error], {})

        self.assertEqual(roots, [])
        self.assertEqual(summaries, [])
        self.assertEqual(cyclic, [])


if __name__ == "__main__":
    unittest.main()
