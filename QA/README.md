# Testing and AI Evaluation

Smart Calendar treats language interpretation and persistent calendar state as distinct testing concerns. Tests run against application components and isolated data, not personal calendar entries.

## Previously recorded result

The prior project QA summary recorded **303 passed, 1 skipped**. This is historical evidence; the current documentation update did not rerun the suite. The skipped test was marked as live.

## Test inventory

| Suite | Previously recorded tests | Focus |
| --- | ---: | --- |
| `test_date_parser.py` | 106 | Hebrew temporal expressions, invalid input and ranges |
| `test_api.py` | 57 | HTTP behavior and application operations |
| `test_calendar_tools.py` | 44 | Tool contracts, validation and calendar behavior |
| `test_llm.py` | 32 | Model orchestration using controlled responses |
| `test_repository.py` | 24 | Persistence and querying |
| `test_eval_harness.py` | 9 | Evaluation machinery, including optional live test |
| `test_migration.py` | 8 | Existing data migration |
| `test_mcp.py` | 7 | Local tool interface |
| `test_security.py` | 7 | Application security behavior |
| `test_day_view_flow.py` | 6 | Day-view workflow |
| `test_deploy_safety.py` | 4 | Deployment safety checks |

## Run the offline suite

From the repository root, with a clean virtual environment:

```bash
pip install -r backend/requirements-dev.txt
python -m pytest
```

The test configuration skips live tests unless explicitly enabled. Use a temporary database and do not use real personal calendar data.

## AI evaluation methodology

The case definitions in `eval_cases.py` derive expected dates from a controlled reference date. The harness evaluates whether the model selects the expected tool and supplies the expected arguments. Cases distinguish single weekdays, weekday filters, title searches, relative dates, month queries and missing information.

An optional live evaluator also checks a complete create/search/update/delete flow using temporary data. Live requests may incur charges and transfer input to the model service; run only with your own authorization and synthetic examples.

## Regression case study: month versus day

A previous QA cycle identified a semantic mismatch: an event title search could find an event inside a month while a month-wide query returned no events. The fix separated whole-month retrieval from single-day interpretation and aligned the deterministic fallback. The engineering lesson is to test intent boundaries, not just well-formed dates.

## Evidence boundaries

Passing mocked tests does not prove live model accuracy. A test count is not a benchmark, and a skipped live test is not a passed live evaluation. Future evaluation should track tool-selection accuracy, argument correctness, clarification behavior and actual state changes separately.
