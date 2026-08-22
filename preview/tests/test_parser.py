import unittest

from preview.csv_parser import CSVParseError, EmployeeRecord, parse_csv
from preview.validation import validate_identities


HEADERS = "employee_id,employee_name,email,manager_id,manager_email,department"


class CSVParserTests(unittest.TestCase):
    def test_rejects_empty_input(self):
        with self.assertRaisesRegex(CSVParseError, "upload is empty"):
            parse_csv(b"")

    def test_accepts_header_only_input_with_no_records(self):
        self.assertEqual(parse_csv(HEADERS.encode()), [])

    def test_rejects_missing_required_header(self):
        headers = HEADERS.replace(",department", "")

        with self.assertRaisesRegex(CSVParseError, "missing: department"):
            parse_csv(headers.encode())

    def test_rejects_unexpected_header(self):
        headers = HEADERS + ",location"

        with self.assertRaisesRegex(CSVParseError, "unexpected: location"):
            parse_csv(headers.encode())

    def test_rejects_duplicate_header(self):
        headers = "employee_id,employee_id,email,manager_id,manager_email,department"

        with self.assertRaisesRegex(CSVParseError, "duplicate column"):
            parse_csv(headers.encode())

    def test_rejects_completely_blank_record(self):
        with self.assertRaisesRegex(CSVParseError, r"Source row 2 has 0 columns"):
            parse_csv((HEADERS + "\n\n").encode())

    def test_six_blank_fields_produce_identity_errors(self):
        records = parse_csv((HEADERS + "\n,,,,,\n").encode())

        valid_records, errors = validate_identities(records)

        self.assertEqual(valid_records, [])
        self.assertEqual(
            [error["code"] for error in errors],
            ["missing_employee_id", "missing_email"],
        )

    def test_supports_utf8_bom_and_preserves_source_row_number(self):
        upload = (
            "\ufeff" + HEADERS + "\nEMP-1,Ada,ada@example.com,,,Engineering\n"
        ).encode("utf-8")

        records = parse_csv(upload)

        self.assertEqual(
            records[0],
            EmployeeRecord(2, "EMP-1", "Ada", "ada@example.com", "", "", "Engineering"),
        )

    def test_trims_values_and_lowercases_email_fields(self):
        upload = (
            HEADERS
            + "\n EMP-1 , Ada Lovelace , ADA@EXAMPLE.COM , MGR-1 , "
            + "MANAGER@EXAMPLE.COM , Engineering \n"
        ).encode()

        record = parse_csv(upload)[0]

        self.assertEqual(record.employee_id, "EMP-1")
        self.assertEqual(record.employee_name, "Ada Lovelace")
        self.assertEqual(record.email, "ada@example.com")
        self.assertEqual(record.manager_id, "MGR-1")
        self.assertEqual(record.manager_email, "manager@example.com")
        self.assertEqual(record.department, "Engineering")

    def test_handles_quoted_comma_containing_name(self):
        upload = (
            HEADERS + '\nEMP-1,"Alvarez, Renée",ada@example.com,,,Engineering\n'
        ).encode()

        record = parse_csv(upload)[0]

        self.assertEqual(record.employee_name, "Alvarez, Renée")

    def test_accepts_arbitrary_header_order(self):
        headers = "department,email,employee_name,manager_email,employee_id,manager_id"
        upload = (headers + "\nEngineering,ada@example.com,Ada,,EMP-1,\n").encode()

        record = parse_csv(upload)[0]

        self.assertEqual(record.employee_id, "EMP-1")
        self.assertEqual(record.email, "ada@example.com")
        self.assertEqual(record.department, "Engineering")

    def test_rejects_malformed_csv_and_incorrect_row_shape(self):
        malformed_csv = (
            HEADERS + '\nEMP-1,"Unclosed,ada@example.com,,,Engineering\n'
        ).encode()
        incorrect_shape = (HEADERS + "\nEMP-1,Ada,ada@example.com\n").encode()

        with self.assertRaises(CSVParseError):
            parse_csv(malformed_csv)
        with self.assertRaisesRegex(CSVParseError, r"Source row 2 has 3 columns"):
            parse_csv(incorrect_shape)

    def test_rejects_invalid_utf8(self):
        with self.assertRaisesRegex(CSVParseError, "not valid UTF-8"):
            parse_csv(HEADERS.encode() + b"\nEMP-1,\xff\n")


if __name__ == "__main__":
    unittest.main()
