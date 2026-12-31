import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from actcheck.cli import main
from actcheck.lines import line_of
from actcheck.page import Page
from actcheck.rules import ASK, FAIL, NONE, PASS, RULES, check, contained, known_language, words
from actcheck.score import judged

ROOT = Path(__file__).resolve().parents[1]


def say(html: str, rule: str, **kw) -> str:
    return check(Page(html, **kw), {rule})[rule][0]


# 1. Four answers

@pytest.mark.parametrize("html, answer", [("<button>Send</button>", PASS), ("<button></button>", FAIL), ("<p>Hello</p>", NONE),
                                          ("<button></button><script>document.body.innerHTML = 'x'</script>", ASK)])
def test_each_check_gives_one_of_four_answers(html, answer):
    assert say(html, "97a4e1") == answer


def test_all_43_rules_answer_on_one_page():
    result = check(Page("<html lang=en><title>Shop</title><h1>Shop</h1>"))
    assert len(result) == 43 and {v for v, _ in result.values()} <= {PASS, FAIL, ASK, NONE}
    assert result["c4a8a4"][0] == ASK and result["b5c3f8"][0] == PASS


def test_rendered_copy_is_not_doubted():
    html = "<button></button><script>document.body.innerHTML = 'x'</script>"
    assert say(html, "97a4e1", rendered=True) == FAIL


# 2. The bakery page has the problems that were put there

def test_bakery_page_problems_and_lines():
    path = ROOT / "demo/bakery.html"
    page, source = Page.open(path), path.read_text()
    found = {(id, line_of(page, source, f.element)) for id, (_, fs) in check(page).items() for f in fs if f.verdict == FAIL}
    assert found == {("b5c3f8", 2), ("b4f0c3", 5), ("bc659a", 6), ("bisz58", 6), ("23a2a8", 14), ("c487ae", 14), ("97a4e1", 15), ("2ee8b8", 16), ("78fd32", 22),
                     ("de46e4", 24), ("73f2c2", 26), ("e086e5", 28), ("4e8ab6", 29), ("674b10", 30), ("d0f69e", 34), ("6cfa84", 38)}


# 3. Hard cases: things a search for missing attributes gets wrong

@pytest.mark.parametrize("html, rule, answer", [
    ("<span id=a>Send</span><button aria-labelledby=a></button>", "97a4e1", PASS),
    ("<span id=a hidden>Send</span><button aria-labelledby=a></button>", "97a4e1", PASS),
    ("<button aria-labelledby=gone></button>", "97a4e1", FAIL),
    ("<button><span aria-hidden=true>Send</span></button>", "97a4e1", FAIL),
    ("<style>.x{display:none}</style><div class=x><button></button></div>", "97a4e1", NONE),
    ("<style>.x{display:none}</style><div class=x style='display:block'><button></button></div>", "97a4e1", FAIL),
    ("<style>button::before{content:'Send'}</style><button></button>", "97a4e1", PASS),
    ("<template><button></button></template>", "97a4e1", NONE),
    ("<details><summary>More</summary><button></button></details>", "97a4e1", NONE),
    ("<fieldset disabled><div aria-hidden=true><input></div></fieldset>", "6cfa84", PASS),
    ("<div inert><div aria-hidden=true><input></div></div>", "6cfa84", PASS),
    ("<img alt='' tabindex=0 src=a.png>", "46ca7f", FAIL),
    ("<table role=presentation><tr><th>A</th></tr></table>", "d0f69e", NONE),
    ("<table><tr><th rowspan=2>Day</th><th>Morning</th></tr><tr><td>8</td></tr></table>", "d0f69e", PASS),
    ("<div style='line-height:1!important'>Short</div>", "78fd32", NONE),
    ("<p style='letter-spacing:0.05em !important; letter-spacing:nonsense !important'>Hello there</p>", "24afc2", FAIL),
    ("<button aria-label='Turn off the light'>Turn off</button>", "2ee8b8", PASS),
    ("<button aria-label='Off turn'>Turn off</button>", "2ee8b8", FAIL),
    ("<button aria-label='Sign-in'>Sign in now</button>", "2ee8b8", FAIL),
    ("<button aria-label='Check in'>Check-in</button>", "2ee8b8", PASS),
    ("<button aria-label='Saint Mary Street'>Saint Mary St.</button>", "2ee8b8", ASK),
    ("<div role=menu><div role=separator></div><div role=menuitem>A</div></div>", "bc4a75", ASK),
    ("<meta http-equiv=refresh content='5: a.html'>", "bc659a", NONE),
])
def test_hard_cases(html, rule, answer):
    assert say(html, rule) == answer


def test_unclosed_and_broken_html_is_read_like_a_browser():
    assert say("<table><button></button><tr><td>1<td>2</table>", "97a4e1") == FAIL
    assert len(check(Page("<<<div <p a=1 a=2 style='}}{;;' tabindex='x'>&#0;</"))) == 43
    assert len(check(Page(""))) == 43


def test_files_outside_the_folder_are_not_opened(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "secret.css").write_text("button{display:none}")
    file = tmp_path / "site/a.html"
    file.write_text("<link rel=stylesheet href='../secret.css'><button></button>")
    page = Page.open(file)
    assert check(page, {"97a4e1"})["97a4e1"][0] == FAIL and "not read" in page.notes[0]


def test_small_parts():
    assert words("Next (soon) Page\u2026") == ["next", "page"] and contained(["b", "c"], list("abcd")) and not contained(["a", "c"], list("abc"))
    assert known_language("en-GB") and known_language("LB") and not known_language("english") and not known_language("i-lux")


# 4. The published score

def test_published_score_is_from_this_code_and_adds_up():
    r = json.loads((ROOT / "study/results.json").read_text())
    for name, digest in r["code"].items():
        assert hashlib.sha256((ROOT / "src/actcheck" / name).read_bytes()).hexdigest() == digest, name
    test = r["halves"]["test"]
    assert all(sum(t.values()) == test["clear_examples"] for t in test["clear"].values())
    us, axe = test["clear"]["actcheck"], test["clear"]["Axe-core"]
    readme = (ROOT / "README.md").read_text()
    assert f'{us["right"]} of {test["clear_examples"]}' in readme and f'| {axe["right"]} |' in readme
    assert us["right"] > test["clear"]["Always says it is fine"]["right"]


def test_how_answers_are_judged():
    assert judged("failed", "passed") == judged("failed", "inapplicable") == "missed"
    assert judged("inapplicable", "passed") == "right" and judged("passed", "failed") == "false alarm" and judged("failed", "cantTell") == "asked"


# 5. The command line and the demo

def test_command_line(tmp_path, capsys):
    good, bad = tmp_path / "good.html", tmp_path / "bad.html"
    good.write_text("<html lang=en><title>Shop</title><h1>Shop</h1></html>")
    bad.write_text("<html lang=en><title>Shop</title>\n<button></button></html>")
    assert main([str(good)]) == 0 and main([str(bad), "--json"]) == 1
    out = capsys.readouterr().out
    report = json.loads(out[out.index("[\n"):])[0]
    fail = next(c for c in report["checks"] if c["verdict"] == FAIL)
    assert fail["rule"] == "97a4e1" and fail["findings"][0]["line"] == 2
    with pytest.raises(SystemExit):
        main([str(tmp_path / "none.html")])


def test_demo_is_one_file_and_passes_its_own_checks():
    done = subprocess.run([sys.executable, "-m", "actcheck", "demo"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    html = (ROOT / "demo/index.html").read_text()
    shown = re.sub(r"<(div class=\"code\"|pre)>.*?</(div></div><div>|pre)", "", html, flags=re.S)
    assert not re.search(r'<(script|link|img|iframe)\b|url\(', shown)
    assert not [id for id, (v, _) in check(Page(html)).items() if v == FAIL]
    assert all(RULES[id].title.replace("'", "&#x27;") in html for id in RULES)
