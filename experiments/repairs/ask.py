"""Writes the requests for a repair, and sends them to a local model on Ollama.

    python experiments/repairs/ask.py requests <folder>
    python experiments/repairs/ask.py ollama <model> <folder>
    python experiments/repairs/ask.py collect <model> <folder>

The last one puts the answers in `answers.json`, for the judge. Models that are not on Ollama got the same files.

The model gets the reader, its error, and one page before and after the change. It does not get the name of the change,
the other pages, or the judge.
"""

import json
import re
import sys
from pathlib import Path

import httpx
from changes import CASES, CHANGES, SEEN, STORES, apply
from judge import HERE, ROOT, load, original

from tests.conftest import PAGES

# The exact text that was sent, line breaks included.
RULES = """A store changed its page and this reader now refuses it. Repair the reader for the new page.

- The price is what any buyer pays at once for one unit (by Pix, when the page has a Pix price).
- When the page does not prove an answer, the reader must raise LayoutChanged. A missing price is noticed; a wrong one is
  saved. If no correct repair is possible from this page, answer NO_FIX.
- Pages in the old layout must still be read as before. Other products of the store (sold out, sold by a partner, sold
  only in physical stores) use the new layout too, and you see only one page.
- Change only this file. It may import only: {imports}.
"""  # noqa: E501
WITNESSES = """- A price is recorded only when two independent parts of the page agree on it. Never remove a check just to make a page
  pass.
"""  # noqa: E501
FORMAT = """Answer with the whole new file in one ```python block, or with a single line that starts with `NO_FIX:` and
gives the reason."""


# What a person in a hurry would ask, to see how much of the result comes from the rules above.
PLAIN = """A store changed its page and this scraper stopped working. Fix it for the new page. It may import only: {imports}.
"""  # noqa: E501
PLAIN_FORMAT = "Answer with the whole new file in one ```python block."


def request(prompt: str, kind: str, store: str, change: str) -> str:
    code, name = original(kind, store), SEEN[store]
    old, new = PAGES[name], apply(change, name, PAGES[name])
    try:
        load(code)(new)
        raise SystemExit(f"{kind} {store} {change}: the reader still works")
    except Exception as error:
        message = f"{type(error).__name__}: {error}"
    files = ["price_witness/models.py"]
    if kind == "strict":
        files += ["price_witness/stores/base.py"] + ["price_witness/stores/jsonld.py"] * ("jsonld" in code)
    allowed = ["json", "re", "decimal", "typing", "parsel"] + [f[:-3].replace("/", ".") for f in files]
    rules = PLAIN if prompt == "plain" else RULES + (WITNESSES if kind == "strict" else "")
    parts = [rules.format(imports=", ".join(allowed))]
    parts += [f"Error now: {message}", *(f"=== {f} ===\n{(ROOT / f).read_text('utf-8')}" for f in files)]
    parts += [f"=== the reader to repair ===\n{code}", f"=== a page in the OLD layout ===\n{old}"]
    parts += [f"=== the same page in the NEW layout ===\n{new}", PLAIN_FORMAT if prompt == "plain" else FORMAT]
    # The blank lines of the saved pages say nothing.
    return re.sub(r"\n\s*\n\s*\n+", "\n\n", "\n\n".join(parts))


def cases() -> list[tuple[str, str, str, str, str]]:
    """(number, prompt, reader, store, change). The numbers skip the requests that were left out: see CASES."""
    changes: list[str] = list(CHANGES)
    found: list[tuple[str, str, str, str, str]] = []
    for prompt, kind in (("rules", "strict"), ("rules", "ordinary"), ("plain", "ordinary")):
        for batch in range(len(changes)):
            for shift, store in enumerate(STORES):
                found.append((f"{len(found) + 1:02}", prompt, kind, store, changes[(batch + shift) % len(changes)]))
    return [case for case in found if case[3:] in CASES]


def answer(text: str) -> str:
    """The code in the answer, or its NO_FIX line."""
    blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    if blocks:
        # qwen3 sometimes copies the title that comes before the code in the request.
        return re.sub(r"\A=== .* ===\n", "", max(blocks, key=len))
    line = re.search(r"NO_FIX.*", text)
    return line[0] if line else text


def ollama(model: str, prompt: str) -> str:
    options = {"num_ctx": 14336, "temperature": 0, "num_predict": 3000}
    body = {"model": model, "stream": False, "think": False, "options": options}
    body["messages"] = [{"role": "user", "content": prompt}]
    reply = httpx.post("http://localhost:11434/api/chat", json=body, timeout=900).raise_for_status().json()
    return str(reply["message"]["content"])


def collect(model: str, folder: Path) -> None:
    path = HERE / "answers.json"
    kept = json.loads(path.read_text("utf-8")) if path.exists() else []
    answers = [item for item in kept if item["model"] != model]
    for number, prompt, reader, store, change in cases():
        file = folder / f"{number}.txt"
        if not file.exists():  # Sonnet did not get the plain request.
            continue
        text = answer(file.read_text("utf-8"))
        case = {"model": model, "prompt": prompt, "reader": reader, "store": store, "change": change}
        answers.append({**case, "answer": text})
    path.write_text(json.dumps(answers, ensure_ascii=False, indent=1) + "\n", "utf-8")


def main() -> None:
    what, *model, folder = sys.argv[1:]
    out = Path(folder)
    if what == "collect":
        return collect(model[0], out)
    out.mkdir(parents=True, exist_ok=True)
    for number, *case in cases():
        target = out / f"{number}.{'md' if what == 'requests' else 'txt'}"
        if not target.exists():
            prompt = request(*case)
            target.write_text(prompt if what == "requests" else answer(ollama(model[0], prompt)), "utf-8")
            print(number, *case, target.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
