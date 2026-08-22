import unittest

from preview.csv_parser import EmployeeRecord
from preview.validation import (
    resolve_manager_relationships,
    validate_and_build_lookup_indexes,
    validate_identities,
)


def employee(
    row: int,
    employee_id: str = "EMP-1",
    email: str = "employee@example.com",
    manager_id: str = "",
    manager_email: str = "",
) -> EmployeeRecord:
    return EmployeeRecord(
        source_row_number=row,
        employee_id=employee_id,
        employee_name=employee_id,
        email=email,
        manager_id=manager_id,
        manager_email=manager_email,
        department="Engineering",
    )


def validation_data(*records: EmployeeRecord):
    return validate_and_build_lookup_indexes(list(records))


class IdentityValidationTests(unittest.TestCase):
    def test_missing_employee_id_is_invalid(self):
        valid_records, errors = validate_identities([employee(2, employee_id="")])

        self.assertEqual(valid_records, [])
        self.assertEqual(errors[0]["code"], "missing_employee_id")
        self.assertEqual(errors[0]["source_row_number"], 2)

    def test_missing_email_is_invalid(self):
        valid_records, errors = validate_identities([employee(2, email="")])

        self.assertEqual(valid_records, [])
        self.assertEqual(errors[0]["code"], "missing_email")
        self.assertEqual(errors[0]["source_row_number"], 2)

    def test_duplicate_employee_id_invalidates_every_involved_row(self):
        first = employee(2, employee_id="DUP-1", email="first@example.com")
        second = employee(3, employee_id="DUP-1", email="second@example.com")

        valid_records, errors = validate_identities([first, second])

        self.assertEqual(valid_records, [])
        self.assertEqual([error["source_row_number"] for error in errors], [2, 3])
        self.assertTrue(
            all(error["code"] == "duplicate_employee_id" for error in errors)
        )

    def test_duplicate_email_invalidates_every_involved_row(self):
        first = employee(2, employee_id="EMP-1", email="same@example.com")
        second = employee(3, employee_id="EMP-2", email="same@example.com")

        valid_records, errors = validate_identities([first, second])

        self.assertEqual(valid_records, [])
        self.assertEqual([error["source_row_number"] for error in errors], [2, 3])
        self.assertTrue(all(error["code"] == "duplicate_email" for error in errors))

    def test_simultaneous_duplicate_id_and_email_is_excluded_from_both_indexes(self):
        first = employee(2, employee_id="DUP-1", email="same@example.com")
        second = employee(3, employee_id="DUP-1", email="same@example.com")

        valid, errors, employees_by_id, employees_by_email = validation_data(
            first,
            second,
        )

        self.assertEqual(valid, [])
        self.assertEqual(
            [error["code"] for error in errors],
            [
                "duplicate_employee_id",
                "duplicate_email",
                "duplicate_employee_id",
                "duplicate_email",
            ],
        )
        self.assertEqual(employees_by_id, {})
        self.assertEqual(employees_by_email, {})

    def test_identity_invalid_rows_are_absent_from_both_lookup_indexes(self):
        duplicate_id_first = employee(2, employee_id="DUP-1", email="first@example.com")
        duplicate_id_second = employee(
            3,
            employee_id="DUP-1",
            email="second@example.com",
        )
        duplicate_email_first = employee(
            4,
            employee_id="EMP-4",
            email="same@example.com",
        )
        duplicate_email_second = employee(
            5,
            employee_id="EMP-5",
            email="same@example.com",
        )

        valid, _, employees_by_id, employees_by_email = validation_data(
            duplicate_id_first,
            duplicate_id_second,
            duplicate_email_first,
            duplicate_email_second,
        )

        self.assertEqual(valid, [])
        self.assertEqual(employees_by_id, {})
        self.assertEqual(employees_by_email, {})

    def test_reference_to_duplicate_identity_is_unresolved(self):
        duplicate_first = employee(2, employee_id="DUP-1", email="first@example.com")
        duplicate_second = employee(3, employee_id="DUP-1", email="second@example.com")
        report = employee(
            4,
            employee_id="REPORT-1",
            email="report@example.com",
            manager_id="DUP-1",
        )

        valid, identity_errors, employees_by_id, employees_by_email = validation_data(
            duplicate_first, duplicate_second, report
        )
        relationships, manager_errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual([record.employee_id for record in valid], ["REPORT-1"])
        self.assertEqual(len(identity_errors), 2)
        self.assertEqual(relationships, {})
        self.assertEqual(manager_errors[0]["code"], "manager_not_found")
        self.assertEqual(manager_errors[0]["source_row_number"], 4)


class ManagerResolutionTests(unittest.TestCase):
    def test_manager_can_appear_after_the_report(self):
        report = employee(
            2,
            employee_id="REPORT-1",
            email="report@example.com",
            manager_id="MGR-1",
        )
        manager = employee(3, employee_id="MGR-1", email="manager@example.com")

        valid, _, employees_by_id, employees_by_email = validation_data(report, manager)
        relationships, errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual(relationships, {"REPORT-1": "MGR-1"})
        self.assertEqual(errors, [])

    def test_resolves_id_only_manager_reference(self):
        manager = employee(2, employee_id="MGR-1", email="manager@example.com")
        report = employee(
            3,
            employee_id="REPORT-1",
            email="report@example.com",
            manager_id="MGR-1",
        )

        valid, _, employees_by_id, employees_by_email = validation_data(manager, report)
        relationships, errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual(relationships, {"REPORT-1": "MGR-1"})
        self.assertEqual(errors, [])

    def test_resolves_email_only_manager_reference(self):
        manager = employee(2, employee_id="MGR-1", email="manager@example.com")
        report = employee(
            3,
            employee_id="REPORT-1",
            email="report@example.com",
            manager_email="manager@example.com",
        )

        valid, _, employees_by_id, employees_by_email = validation_data(manager, report)
        relationships, errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual(relationships, {"REPORT-1": "MGR-1"})
        self.assertEqual(errors, [])

    def test_both_manager_references_must_resolve_to_the_same_employee(self):
        manager = employee(2, employee_id="MGR-1", email="manager@example.com")
        report = employee(
            3,
            employee_id="REPORT-1",
            email="report@example.com",
            manager_id="MGR-1",
            manager_email="manager@example.com",
        )

        valid, _, employees_by_id, employees_by_email = validation_data(manager, report)
        relationships, errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual(relationships, {"REPORT-1": "MGR-1"})
        self.assertEqual(errors, [])

    def test_conflicting_manager_references_are_invalid(self):
        first_manager = employee(2, employee_id="MGR-1", email="first@example.com")
        second_manager = employee(3, employee_id="MGR-2", email="second@example.com")
        report = employee(
            4,
            employee_id="REPORT-1",
            email="report@example.com",
            manager_id="MGR-1",
            manager_email="second@example.com",
        )

        valid, _, employees_by_id, employees_by_email = validation_data(
            first_manager, second_manager, report
        )
        relationships, errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual(relationships, {})
        self.assertEqual(errors[0]["code"], "manager_reference_conflict")

    def test_missing_manager_is_an_error(self):
        report = employee(
            2,
            employee_id="REPORT-1",
            email="report@example.com",
            manager_id="MISSING",
        )

        valid, _, employees_by_id, employees_by_email = validation_data(report)
        relationships, errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual(relationships, {})
        self.assertEqual(errors[0]["code"], "manager_not_found")

    def test_self_management_is_an_error(self):
        record = employee(
            2,
            employee_id="EMP-1",
            email="employee@example.com",
            manager_id="EMP-1",
        )

        valid, _, employees_by_id, employees_by_email = validation_data(record)
        relationships, errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual(relationships, {})
        self.assertEqual(errors[0]["code"], "self_management")

    def test_manager_error_employee_is_accepted_but_not_root_or_relationship(self):
        report = employee(
            2,
            employee_id="REPORT-1",
            email="report@example.com",
            manager_email="missing@example.com",
        )

        valid, identity_errors, employees_by_id, employees_by_email = validation_data(
            report
        )
        relationships, manager_errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual([record.employee_id for record in valid], ["REPORT-1"])
        self.assertEqual(identity_errors, [])
        self.assertEqual(relationships, {})
        self.assertEqual(manager_errors[0]["code"], "manager_not_found")

    def test_manager_with_invalid_own_manager_reference_can_receive_a_valid_report(
        self,
    ):
        manager = employee(
            2,
            employee_id="MGR-1",
            email="manager@example.com",
            manager_id="MISSING",
        )
        report = employee(
            3,
            employee_id="REPORT-1",
            email="report@example.com",
            manager_id="MGR-1",
        )

        valid, _, employees_by_id, employees_by_email = validation_data(manager, report)
        relationships, errors = resolve_manager_relationships(
            valid, employees_by_id, employees_by_email
        )

        self.assertEqual(relationships, {"REPORT-1": "MGR-1"})
        self.assertEqual([error["code"] for error in errors], ["manager_not_found"])


if __name__ == "__main__":
    unittest.main()
