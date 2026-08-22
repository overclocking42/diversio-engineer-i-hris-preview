from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase


SAMPLE_CSV = Path(__file__).resolve().parents[2] / "sample_data" / "sample_hris.csv"
HEADERS = b"employee_id,employee_name,email,manager_id,manager_email,department"
SYNTHETIC_CSV = b"""employee_id,employee_name,email,manager_id,manager_email,department
DUP-900,Duplicate One,dup.one@example.com,,,Operations
ROOT-900,Root Nine,root.nine@example.com,,,Operations
TEAM-901,Alpha Nine,alpha.nine@example.com,TEAM-902,,Operations
TEAM-902,Beta Nine,beta.nine@example.com,TEAM-901,,Operations
BROKEN-900,Broken Nine,broken.nine@example.com,MISSING-900,,Operations
DUP-900,Duplicate Two,dup.two@example.com,,,Operations
"""


class UploadViewTests(TestCase):
    def test_get_renders_upload_form(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'type="file"')
        self.assertContains(response, "Preview import")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_post_without_file_shows_useful_error(self):
        response = self.client.post("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please choose a CSV file to upload.")
        self.assertNotContains(response, "Total source rows")

    def test_post_with_synthetic_csv_renders_exact_preview(self):
        upload = SimpleUploadedFile(
            "synthetic.csv",
            SYNTHETIC_CSV,
            content_type="text/csv",
        )

        response = self.client.post("/", {"file": upload})

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "<tr><th>Total source rows</th><td>6</td></tr>",
            html=True,
        )
        self.assertContains(
            response,
            "<tr><th>Accepted employees</th><td>4</td></tr>",
            html=True,
        )
        self.assertContains(
            response,
            "<tr><th>Validation errors</th><td>3</td></tr>",
            html=True,
        )
        self.assertContains(
            response,
            "<tr><th>Reporting cycles</th><td>2</td></tr>",
            html=True,
        )
        self.assertEqual(
            [employee.employee_id for employee in response.context["roots"]],
            ["ROOT-900"],
        )
        self.assertEqual(
            response.context["manager_summaries"],
            [
                {
                    "employee_id": "TEAM-901",
                    "employee_name": "Alpha Nine",
                    "direct_report_count": 1,
                },
                {
                    "employee_id": "TEAM-902",
                    "employee_name": "Beta Nine",
                    "direct_report_count": 1,
                },
            ],
        )
        self.assertEqual(
            response.context["cyclic_employee_ids"],
            ["TEAM-901", "TEAM-902"],
        )
        self.assertEqual(
            [
                (error["source_row_number"], error["code"])
                for error in response.context["validation_errors"]
            ],
            [
                (2, "duplicate_employee_id"),
                (6, "manager_not_found"),
                (7, "duplicate_employee_id"),
            ],
        )
        self.assertContains(response, "Root Nine")
        self.assertContains(response, "TEAM-901")
        self.assertContains(response, "TEAM-902")

    def test_post_with_sample_csv_is_a_smoke_test(self):
        upload = SimpleUploadedFile(
            "sample_hris.csv",
            SAMPLE_CSV.read_bytes(),
            content_type="text/csv",
        )

        response = self.client.post("/", {"file": upload})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Total source rows")
        self.assertContains(response, "Accepted employees")
        self.assertContains(response, "Managers and direct reports")
        self.assertContains(response, "Reporting cycle members")

    def test_post_with_empty_upload_shows_user_facing_error(self):
        upload = SimpleUploadedFile("empty.csv", b"", content_type="text/csv")

        response = self.client.post("/", {"file": upload})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The upload is empty; a header row is required.")
        self.assertNotContains(response, "Total source rows")

    def test_post_with_invalid_utf8_shows_user_facing_error(self):
        upload = SimpleUploadedFile(
            "invalid.csv",
            HEADERS + b"\nSYN-1,Name,invalid@example.com,,,Operations\xff\n",
            content_type="text/csv",
        )

        response = self.client.post("/", {"file": upload})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The upload is not valid UTF-8 text.")
        self.assertNotContains(response, "Total source rows")

    def test_post_with_malformed_csv_shows_user_facing_error(self):
        malformed = SimpleUploadedFile(
            "malformed.csv",
            HEADERS + b'\nEMP-1,"Unclosed,employee@example.com,,,Engineering\n',
            content_type="text/csv",
        )

        response = self.client.post("/", {"file": malformed})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Malformed CSV")
        self.assertNotContains(response, "Total source rows")
