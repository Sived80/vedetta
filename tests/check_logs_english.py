# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The service log (stdout/stderr: docker logs, podman logs, the log of the app in Home Assistant, the exports) is in English (#121): it
is read by whoever troubleshoots, in any language, and the page shows each person the translated event log instead.
The Italian vocabulary is taken from the app's own translations: the words of locales/it that no English, German or French text uses. A
text passed to the logger, or to a helper that writes the log (emit_alert, on_alert, _say, _tell, log), must contain none of them; nor may
a text returned by a function that makes a log line (LABELS: the label of each nmap run, the reason Home Assistant is not reachable).
    python tools/run_test.py check_logs_english.py"""
import ast
import json
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "vedetta" / "app"
CALLS = {"debug", "info", "warning", "warn", "error", "exception", "critical", "log", "_say", "_tell", "emit_alert", "on_alert"}
NOT_ITALIAN = {"query"}       # words of the Italian texts that are English too
EXTRA_ITALIAN = {"avviata", "avviato", "assente"}      # Italian words of old log lines that no translation uses
LABELS = {"_describe_nmap", "missing_token"}           # functions whose returned text goes into the log
WORD = re.compile(r"[A-Za-zÀ-ÿ]{3,}")
failures = []


def check(cond: bool, msg: str) -> None:
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


def words(obj, out: set) -> set:
    if isinstance(obj, dict):
        for v in obj.values():
            words(v, out)
    elif isinstance(obj, list):
        for v in obj:
            words(v, out)
    elif isinstance(obj, str):
        out.update(w.lower() for w in WORD.findall(re.sub(r"\{[^}]*\}", " ", obj)))
    return out


def vocabulary(lang: str) -> set:
    out: set = set()
    for f in (APP / "locales" / lang).glob("*.json"):
        words(json.loads(f.read_text(encoding="utf-8")), out)
    return out


def italian_words(text: str, vocab: set) -> list[str]:
    found = [w for w in WORD.findall(text) if w.lower() in vocab]
    return found or [w for w in WORD.findall(text) if re.search(r"[àèéìòù]", w)]


def _strings(node):
    for c in ast.walk(node):
        if isinstance(c, ast.Constant) and isinstance(c.value, str):
            yield c.lineno, c.value


def _assigned(scope) -> dict:
    """{variable: [values]} of the plain assignments in a function (or module): a text kept in a variable before it is logged."""
    out: dict = {}
    for node in ast.walk(scope):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out.setdefault(target.id, []).append(node.value)
    return out


def log_texts(source: str):
    """(line, text) of every string inside a call that writes the log, also through a variable assigned in the same function."""
    tree = ast.parse(source)
    scopes = [tree] + [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for scope in scopes:
        assigned = _assigned(scope)
        for node in ast.walk(scope):
            if isinstance(node, ast.Call):
                f = node.func
                name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
                if name in CALLS:
                    yield from _strings(node)
                    for arg in node.args:
                        if isinstance(arg, ast.Name):
                            for value in assigned.get(arg.id, []):
                                yield from _strings(value)


vocab = (vocabulary("it") - vocabulary("en") - vocabulary("de") - vocabulary("fr") - NOT_ITALIAN) | EXTRA_ITALIAN
check(len(vocab) > 500, "the Italian vocabulary is read from the translations: %d words" % len(vocab))

found = []
for path in sorted(APP.rglob("*.py")):
    for line, text in log_texts(path.read_text(encoding="utf-8")):
        it = italian_words(text, vocab)
        if it:
            found.append("%s:%d %r %s" % (path.relative_to(APP).as_posix(), line, text[:80], it[:3]))
for path in sorted(APP.rglob("*.py")):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in LABELS:
            for ret in ast.walk(node):
                if isinstance(ret, ast.Return) and ret.value is not None:
                    for c in ast.walk(ret.value):
                        if isinstance(c, ast.Constant) and isinstance(c.value, str) and italian_words(c.value, vocab):
                            found.append("%s:%d %r %s" % (path.relative_to(APP).as_posix(), c.lineno, c.value[:80], italian_words(c.value, vocab)[:3]))
found = list(dict.fromkeys(found))
check(not found, "every log text is in English (%d in Italian)" % len(found))
for f in found[:40]:
    print("     " + f)

# The rule itself, on invented code.
sample = 'log.info("Scansione fallita su %s", ip)\nlogger.warning("Scan failed on %s", ip)\nstate.emit_alert(f"{x}: porta aperta", "k")\n'
hits = sorted({t for _, t in log_texts(sample) if italian_words(t, vocab)})
check(hits == [": porta aperta", "Scansione fallita su %s"], "Italian log texts are found, English ones are not: %s" % hits)
sample = 'def f(x):\n    text = f"Dispositivo nuovo: {x}"\n    other = "Rete"\n    logger.info(text)\n'
hits = sorted({t for _, t in log_texts(sample) if italian_words(t, vocab)})
check(hits == ["Dispositivo nuovo: "], "a text kept in a variable and then logged is found too: %s" % hits)

if failures:
    print("\n%d FAILED" % len(failures))
    sys.exit(1)
print("ALL OK")
