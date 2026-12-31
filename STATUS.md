# Status

**Done.** Tests: `37 passed`. Demo: `uv run actcheck demo` (well under a second, offline).

| Criterion | Evidence |
|---|---|
| 1. Four answers | `test_each_check_gives_one_of_four_answers`, `test_all_43_rules_answer_on_one_page` |
| 2. Sample page | `test_bakery_page_problems_and_lines`: 16 problems, 16 right lines, nothing extra |
| 3. Hard cases | `test_hard_cases` (23 cases), `test_unclosed_and_broken_html_is_read_like_a_browser` |
| 4. Fair score | `study/results.json`, `test_published_score_is_from_this_code_and_adds_up`: 284 of 293, axe-core 278 |
| 5. Command line | `test_command_line` |
| 6. Demo | `test_demo_is_one_file_and_passes_its_own_checks` |

## Known gaps

- Five wrong answers on the set-aside half are known and left in place (see README). Fixing them needs a new score, marked as a second look.
- Not measured on whole live sites. No colour contrast.
- Pages changed by scripts need a copy saved from a browser and `--rendered`.
