# HRIS Import Preview

## 1. Setup and Run

The commands below are for macOS/Linux.

### If Django 6.0.3 is already installed

```bash
git clone https://github.com/overclocking42/diversio-engineer-i-hris-preview.git

cd diversio-engineer-i-hris-preview

python3 manage.py check

python3 manage.py test

python3 manage.py runserver
```

### If Django 6.0.3 is not installed

```bash
git clone <repository-url>

cd diversio-engineer-i-hris-preview

python3 manage.py check

python3 manage.py test

python3 manage.py runserver
```

Open the development-server URL shown by Django, normally `http://127.0.0.1:8000/`, and upload `sample_data/sample_hris.csv`. No database setup is required. The project uses an in-memory SQLite configuration and does not persist employee or relationship data.

## 2. Overview

I built this as a small Django application for reviewing an HRIS CSV before import. It parses and normalizes the file, validates employee identities and manager references, analyzes reporting relationships, and renders the results as an in-memory preview.

## 3. What the preview shows

- Total source rows
- Accepted employees
- Row-level validation errors with source row numbers
- Root employees
- Managers and direct-report counts
- Reporting-cycle members
- A clear error for malformed uploads

## 4. CSV contract

The required columns are:

```text
employee_id,employee_name,email,manager_id,manager_email,department
```

Column order can vary. I trim surrounding whitespace from every value, lowercase `email` and `manager_email`, and keep employee IDs case-sensitive. UTF-8 files with or without a BOM are supported. The standard CSV parser handles quoted values, including names containing commas.

## 5. Processing flow

```text
CSV upload
→ parse and normalize
→ validate identities
→ build ID/email lookup dictionaries
→ resolve managers
→ analyze hierarchy
→ render HTML preview
```

`csv_parser.py` converts upload bytes into source-ordered immutable `EmployeeRecord` values. `validation.py` removes invalid identities, builds `employees_by_id` and `employees_by_email`, and creates valid `manager_links` shaped as `employee_id -> manager_id`.

`hierarchy.py` uses only accepted employees and valid links to find roots, direct-report counts, and reporting-cycle members. The Django view only coordinates these functions and prepares template context, so the core logic can be tested without a browser.

## 6. Validation and hierarchy rules

`employee_id` and `email` are required and unique after normalization. Every row involved in a duplicate ID or email is invalid and is excluded from both lookup dictionaries. A later employee referring to an excluded duplicate therefore receives an unresolved-manager error.

Manager resolution supports these cases:

- Both manager fields blank: the employee is a root candidate.
- `manager_id` only: exact employee-ID lookup.
- `manager_email` only: normalized email lookup.
- Both supplied: both references must resolve to the same employee.

Missing managers, conflicting references, and self-management create validation errors. They do not invalidate an otherwise valid employee identity, but they create no reporting relationship and do not make that employee a root. A manager can still receive valid reports even when its own manager reference is invalid.

For hierarchy analysis, a valid relationship is:

```text
employee_id → manager_id
```

Direct-report counts use only valid relationships. Cycle detection is iterative and marks only employees inside the repeated path. For example:

```text
C → A → B → A
```

Only A and B are cycle members; C only reports into the cycle.

## 7. Edge cases considered

I considered the cases most likely to cause incorrect HRIS previews:

- A manager can appear later in the CSV because I index all valid identities before resolving manager references. Source order does not matter.
- If an employee ID or email is duplicated, every involved row is rejected. I never choose one duplicate arbitrarily.
- If another employee references a duplicated identity, that identity is absent from the lookup indexes, so the reference is reported as unresolved rather than treated as ambiguous.
- When both manager fields are supplied, both must resolve to the same employee. Otherwise I report a conflict.
- If a manager is not found, an employee with a valid identity remains accepted, but creates no relationship and is not a root.
- Self-management is reported as an error. The employee remains accepted, but creates no relationship.
- A manager can have its own invalid manager reference and still receive valid reports.
- An employee that reports into a cycle is not marked cyclic unless it is actually inside the cycle.
- Multiple independent cycles are detected independently.
- Long reporting chains use iterative cycle detection rather than recursion.
- Quoted CSV values can contain commas, including in employee names.
- UTF-8 BOMs, surrounding whitespace, and lowercase email normalization are handled during parsing.
- Invalid encoding, headers, quoting, or row shapes produce a clear upload error instead of partial results.

These cases are covered by focused parser, validation, hierarchy, and Django integration tests where appropriate.

## 8. Complexity

For `n` source records or relationships, parsing, identity validation, lookup construction, manager resolution, direct-report counting, and cycle detection are O(n). Validation errors are combined with a linear merge so the view does not perform an additional sort.

The application uses O(n) auxiliary memory for records, dictionaries, links, errors, traversal state, and results. Dictionary lookups avoid scanning the complete employee list for every manager reference, and iterative cycle detection avoids recursion-depth problems. I have not claimed or run a benchmark.

## 9. Testing

```bash
python3 manage.py test
python3 manage.py check
```

The current suite has 44 passing tests across four areas:

- Parser and normalization: BOMs, whitespace, quoted commas, header errors, malformed rows, empty input, and invalid UTF-8.
- Identity and manager validation: required fields, duplicates, invalid duplicate references, lookup modes, conflicts, missing managers, self-management, and manager errors.
- Hierarchy analysis: roots, direct reports, cycles, downstream employees, independent cycles, and long chains.
- Django views: upload form, missing files, exact synthetic results, sample smoke upload, empty uploads, invalid UTF-8, and malformed CSV.

The main integration test uses synthetic employee IDs and names rather than relying on the supplied sample's contents.

## 10. Project structure

```text
diversio-engineer-i-hris-preview/
├── manage.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── config/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── preview/
│   ├── __init__.py
│   ├── apps.py
│   ├── csv_parser.py
│   ├── validation.py
│   ├── hierarchy.py
│   ├── views.py
│   ├── urls.py
│   ├── templates/
│   │   └── preview/
│   │       └── upload.html
│   └── tests/
│       ├── __init__.py
│       ├── test_parser.py
│       ├── test_validation.py
│       ├── test_hierarchy.py
│       └── test_views.py
│
└── sample_data/
    └── sample_hris.csv
```

- `csv_parser.py`: decoding, CSV structure, normalization, and source-row tracking.
- `validation.py`: identity validation, lookup indexes, manager resolution, and validation errors.
- `hierarchy.py`: roots, direct-report summaries, and cycle detection.
- `views.py`: HTTP handling, upload orchestration, and template context.
- `upload.html`: plain HTML presentation only.

## 11. Assumptions and limitations

- Source row numbers are logical CSV records: the header is row 1 and the first employee record is row 2.
- Identity-invalid rows cannot participate in manager lookup or hierarchy analysis.
- Manager errors do not remove otherwise accepted employees.
- Processing is request-scoped and in memory.
- The complete employee table is rendered at once, so very large previews may produce a large HTML response.
- There is no persistence, authentication, or production deployment configuration because those were outside this exercise.

## 12. AI-assisted development

I used Codex during development, but I broke the work into stages instead of asking it to generate the whole application blindly. I worked through project setup, parsing, validation, hierarchy analysis, Django integration, UI simplification, testing, and final cleanup. I ran tests and Django checks after the implementation stages, reviewed the generated code, and manually tested the supplied sample and a different synthetic CSV.

One concrete simplification was removing the idea of separate `SourceRow` and `Employee` domain types. They duplicated the same fields, so I kept one frozen `EmployeeRecord` data container and used plain functions for the business logic. I also removed redundant root calculation and sample-specific correctness assertions during the final cleanup.


## 13. Scope

I intentionally kept this as a small exercise implementation. It does not include authentication, database persistence, a frontend framework, background jobs, production deployment, or unrelated features. The goal is a reliable import preview rather than a production HR platform.
