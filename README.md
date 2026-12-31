# actcheck

Many web pages have small faults that shut out people who use a screen reader, a keyboard or voice control. Checking tools find some of them, but a tool that stays quiet when it isn't sure lets people think the page is fine.

actcheck runs 43 of W3C's published test rules on a saved web page. Each answer is pass, fail, does not apply, or **needs a person**.

![A bakery's order page with its faulty lines marked, and the list of problems beside it](demo/screenshot.png)

## Quick start

```sh
uv run actcheck demo            # checks the sample page, writes demo/index.html
uv run actcheck page.html       # check your own page
uv run actcheck page.html --rendered --json
```

It exits with 1 when something fails, so it can stop a build. If scripts build your page, save it from a browser after it has loaded and add `--rendered`. Use `--root` for the folder that addresses starting with `/` belong to.

## How it works

1. It reads the page the way a browser does (html5lib), including unclosed tags.
2. It works out a small part of the styles: what is hidden, off the screen, or out of the Tab order.
3. It works out each element's role and name, following the main steps of W3C's standards.
4. Each check picks the elements its rule applies to and tests them. No elements means the rule does not apply.
5. It says "needs a person" when the answer depends on meaning ("does this title fit the page?"), on a script, or on a line break it can't measure.

It never runs the page's scripts, fetches anything or uses a language model.

## Measured results

W3C publishes small example pages for each rule, with the right answer. A hash of each example's id split those for the 43 rules in half before any code was written. 349 were used to build the checker. The other 326 were set aside and scored once, and the code has not changed since.

37 of the rules can be settled by a program. On their 293 set-aside examples (107 with a problem in them), with the other tools' answers taken from the reports W3C publishes:

| Tool | Right | Missed a problem | False alarm | Needs a person | Not tested |
|---|---|---|---|---|---|
| SortSite 2026.63 | 293 | 0 | 0 | 0 | 0 |
| Total Validator (+Browser) 17.4.0 | 289 | 0 | 0 | 4 | 0 |
| **actcheck** | 284 | 4 | 1 | 4 | 0 |
| Alfa 0.118.0 (automatic) | 279 | 0 | 2 | 1 | 11 |
| axe-core 4.14.1 | 278 | 5 | 1 | 1 | 8 |
| QualWeb 3.0.0 | 269 | 0 | 0 | 0 | 24 |
| Equal Access 3.1.42 | 241 | 10 | 4 | 4 | 34 |
| Always says "fine" | 186 | 107 | 0 | 0 | 0 |

- actcheck was right on 284 of 293, or 96.9%. The lead over axe-core is 2 points, and it could be chance: the 95% range is -2.5 to +7.9 points when rules are drawn again at random.
- The table shows some of the 15 tools W3C has reports for. The demo page shows all of them.
- Two paid tools do better. All the tools' makers can see every example while they build, and they report their own results. So this table shows actcheck keeps up. It does not show it is a better tool.
- "Right" is counted W3C's way: fail the failing examples and nothing else. "Passes" and "does not apply" count as the same answer.
- Six more rules ask whether words make sense. actcheck only finds what to read. Of their 33 set-aside examples it sent 23 to a person, and it was right that the other 10 had nothing to check. It never decides that words are bad.
- On the half used for building it was right on 296 of 299 and asked on 3.

The five wrong answers, left as they are so the score stays true:

- `user-scalable=0.5` and `user-scalable=invalid` stop zooming too, and it only knows `no` and `0` (2 missed)
- a list that holds only empty boxes passes (1 missed)
- a heading marked as decoration with an empty `aria-label` is taken as decoration (1 missed)
- a menu group inside another menu group is called wrong (1 false alarm)

## Limits

- **Passing all 43 checks does not mean a page is accessible.** W3C has more rules, and many barriers have no rule. Colour contrast is not checked.
- The examples are small and tidy. It has not been measured on whole live sites.
- If an inline script changes the page, every answer becomes "needs a person" unless you use `--rendered`.
- Styles in files are read only when the file is next to the page. If one can't be read, it says so.
- It guesses the width of text to tell if a line wraps, on a screen 1280 pixels wide.
- This is not legal advice, and a clean result is not proof that a law or standard is met.

## Where the data comes from

- W3C ACT Rules, example pages and tool reports: https://www.w3.org/WAI/standards-guidelines/act/rules/ (fetched 2026-12-31). Six example pages are in `demo/w3c/`, unchanged. `scripts/get_data.sh` fetches the rest.
- Roles and attributes: WAI-ARIA 1.2, https://www.w3.org/TR/wai-aria-1.2/
- Language codes: IANA Language Subtag Registry
- `demo/bakery.html` is made up for the demo.

Licences are in [DATA_LICENSES.md](DATA_LICENSES.md). To score again: `sh scripts/get_data.sh`, then `uv run python scripts/final_score.py data/w`. Our code is MIT.
