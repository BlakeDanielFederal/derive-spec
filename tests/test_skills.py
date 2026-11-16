"""The operator skills (add-ds2-skills): install/list with the keep-when-edited record,
and the lint every shipped skill passes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from derive_spec_v2 import skills
from derive_spec_v2.cli import _ListByDefault, app
from derive_spec_v2.skills import SKILL_NAMES, inventory, record_path, skill_rel

# ---------------------------------------------------------------------------
# install and list (D2, D3), over a stand-in bundle so the rule is tested apart from the texts


def fake_text(name: str, version: int = 1) -> bytes:
    return f"---\nname: {name}\ndescription: stand-in {name}\n---\nversion {version}\n".encode()


@pytest.fixture
def shipped(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    """The bundle install and list see; tests change it to ship a newer package."""
    texts = {name: fake_text(name) for name in SKILL_NAMES}
    monkeypatch.setattr(skills, "bundle", lambda: dict(texts))
    return texts


def cli(*args: str) -> tuple[int, dict[str, Any]]:
    result = CliRunner().invoke(app, [*args, "--json"])
    return result.exit_code, json.loads(result.output)


def recorded(ws: Path) -> dict[str, str]:
    return json.loads(record_path(ws).read_text())["written"]


def test_a_fresh_workspace_gets_every_skill_and_a_record(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    code, payload = cli("skills", "install", "--into", str(ws))
    assert code == 0, payload
    assert payload["written"] == [skill_rel(name) for name in SKILL_NAMES]
    assert payload["kept"] == [] and payload["unchanged"] == [] and payload["findings"] == []
    for name in SKILL_NAMES:
        assert (ws / ".claude" / "skills" / name / "SKILL.md").read_bytes() == shipped[name]
    assert len(recorded(ws)) == len(SKILL_NAMES) == 11
    record = json.loads(record_path(ws).read_text())
    assert record["version"] and record["at"]


def test_a_second_install_changes_nothing(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    cli("skills", "install", "--into", str(tmp_path))
    before = record_path(tmp_path).read_bytes()
    code, payload = cli("skills", "install", "--into", str(tmp_path))
    assert code == 0 and payload["written"] == [] and len(payload["unchanged"]) == 11
    assert record_path(tmp_path).read_bytes() == before  # the record is not even re-stamped


def test_an_edited_skill_is_kept_and_an_untouched_one_upgraded(
    tmp_path: Path, shipped: dict[str, bytes]
) -> None:
    cli("skills", "install", "--into", str(tmp_path))
    review = tmp_path / skill_rel("ds2-review")
    review.write_text(review.read_text() + "my own step\n")
    old_review_hash = recorded(tmp_path)[skill_rel("ds2-review")]
    shipped["ds2-draft"] = fake_text("ds2-draft", 2)  # a newer ds2 ships a newer draft skill
    shipped["ds2-review"] = fake_text("ds2-review", 2)

    code, payload = cli("skills", "install", "--into", str(tmp_path))
    assert code == 1
    assert payload["written"] == [skill_rel("ds2-draft")]
    assert payload["kept"] == [skill_rel("ds2-review")]
    assert len(payload["unchanged"]) == 9
    assert [(f["code"], f["element"]) for f in payload["findings"]] == [("W_SKILLS_KEPT", "ds2-review")]
    assert "my own step" in review.read_text()
    assert (tmp_path / skill_rel("ds2-draft")).read_bytes() == shipped["ds2-draft"]
    assert recorded(tmp_path)[skill_rel("ds2-review")] == old_review_hash  # still what ds2 last wrote


def test_a_skill_added_by_a_newer_ds2_is_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    older = {name: fake_text(name) for name in SKILL_NAMES if name != "ds2-sites"}
    monkeypatch.setattr(skills, "bundle", lambda: dict(older))
    skills.install(tmp_path)
    assert len(recorded(tmp_path)) == 10
    before = {rel: (tmp_path / rel).read_bytes() for rel in recorded(tmp_path)}

    newer = {name: fake_text(name) for name in SKILL_NAMES}
    monkeypatch.setattr(skills, "bundle", lambda: dict(newer))
    outcome = skills.install(tmp_path)
    assert outcome.written == [skill_rel("ds2-sites")] and outcome.kept == []
    assert len(recorded(tmp_path)) == 11
    assert {rel: (tmp_path / rel).read_bytes() for rel in before} == before


def test_a_copy_with_no_record_is_kept_unless_it_is_the_shipped_text(
    tmp_path: Path, shipped: dict[str, bytes]
) -> None:
    (tmp_path / skill_rel("ds2-setup")).parent.mkdir(parents=True)
    (tmp_path / skill_rel("ds2-setup")).write_text("hand written\n")
    (tmp_path / skill_rel("ds2-extract")).parent.mkdir(parents=True)
    (tmp_path / skill_rel("ds2-extract")).write_bytes(shipped["ds2-extract"])
    outcome = skills.install(tmp_path)
    assert outcome.kept == [skill_rel("ds2-setup")]
    assert skill_rel("ds2-extract") in outcome.unchanged
    assert (tmp_path / skill_rel("ds2-setup")).read_text() == "hand written\n"
    assert skill_rel("ds2-setup") not in recorded(tmp_path)  # ds2 never wrote it


def test_list_shows_each_state_and_writes_nothing(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    skills.install(tmp_path)
    (tmp_path / skill_rel("ds2-review")).write_text("edited\n")
    (tmp_path / skill_rel("ds2-tracker")).unlink()
    shipped["ds2-prepare"] = fake_text("ds2-prepare", 2)  # the installed copy is now outdated
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    code, payload = cli("skills", "list", "--into", str(tmp_path))
    assert code == 0
    states = {skill["name"]: skill["state"] for skill in payload["skills"]}
    assert states["ds2-review"] == "edited"
    assert states["ds2-tracker"] == "absent"
    assert states["ds2-prepare"] == "outdated"
    assert sorted(states.values()).count("installed") == 8
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before
    roles = {skill["name"]: skill["role"] for skill in payload["skills"]}
    assert roles["ds2-setup"] == "chain" and roles["ds2-status"] == "companion"
    assert [skill["name"] for skill in payload["skills"]] == list(SKILL_NAMES)


def test_list_without_installed_skills_shows_no_state(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    assert inventory(tmp_path) == dict.fromkeys(SKILL_NAMES)
    code, payload = cli("skills", "list", "--into", str(tmp_path))
    assert code == 0 and all(skill["state"] is None for skill in payload["skills"])
    assert payload["skills"][0]["description"] == "stand-in ds2-setup"


def test_installing_into_a_run_directory_warns(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    (tmp_path / ".derive-spec").mkdir()
    (tmp_path / ".derive-spec" / "state.json").write_text("{}")
    code, payload = cli("skills", "install", "--into", str(tmp_path))
    assert code == 1 and [f["code"] for f in payload["findings"]] == ["W_SKILLS_RUN_DIR"]
    assert len(payload["written"]) == 11  # an explicit directory is still obeyed


def test_the_directory_comes_from_the_config_file(
    tmp_path: Path, shipped: dict[str, bytes], monkeypatch: pytest.MonkeyPatch
) -> None:
    conf = tmp_path / "conf"
    conf.mkdir()
    (conf / "derive-spec.yaml").write_text("skills:\n  into: ../ws\n")
    (tmp_path / "ws").mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    code, payload = cli("skills", "install", "--config", str(conf / "derive-spec.yaml"))
    assert code == 0, payload
    assert (tmp_path / "ws" / skill_rel("ds2-setup")).is_file()
    assert not (elsewhere / ".claude").exists()


def test_the_default_directory_is_the_working_directory(
    tmp_path: Path, shipped: dict[str, bytes], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["skills", "install"])
    assert result.exit_code == 0, result.output
    assert "wrote     .claude/skills/ds2-setup/SKILL.md" in result.output
    assert (tmp_path / skill_rel("ds2-handoff")).is_file()


def test_a_missing_directory_is_refused_not_created(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    code, payload = cli("skills", "install", "--into", str(tmp_path / "typo"))
    assert code == 2 and [f["code"] for f in payload["findings"]] == ["E_CONFIG"]
    assert not (tmp_path / "typo").exists()


def test_a_file_that_cannot_be_written_is_reported_and_the_rest_installed(
    tmp_path: Path, shipped: dict[str, bytes]
) -> None:
    (tmp_path / skill_rel("ds2-review")).mkdir(parents=True)  # a directory where SKILL.md goes
    (tmp_path / ".claude" / "skills" / "ds2-draft").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / ".claude" / "skills" / "ds2-draft").write_text("a file where the skill directory goes")
    code, payload = cli("skills", "install", "--into", str(tmp_path))
    assert code == 2
    errors = {(f["code"], f["element"]) for f in payload["findings"]}
    assert errors == {("E_CONFIG", "ds2-review"), ("E_CONFIG", "ds2-draft")}
    assert len(payload["written"]) == 9
    assert set(recorded(tmp_path)) == {skill_rel(name) for name in SKILL_NAMES} - {
        skill_rel("ds2-review"),
        skill_rel("ds2-draft"),
    }  # what was written is recorded even though two files failed
    assert inventory(tmp_path)["ds2-review"] == "edited"  # not ds2's file


def test_an_unreadable_record_is_reported_and_nothing_is_written(
    tmp_path: Path, shipped: dict[str, bytes]
) -> None:
    skills.install(tmp_path)
    record_path(tmp_path).write_text("{not json")
    shipped["ds2-draft"] = fake_text("ds2-draft", 2)
    before = (tmp_path / skill_rel("ds2-draft")).read_bytes()
    code, payload = cli("skills", "install", "--into", str(tmp_path))
    assert code == 2 and [f["code"] for f in payload["findings"]] == ["E_CONFIG"]
    assert "skills record" in payload["findings"][0]["message"]
    assert (tmp_path / skill_rel("ds2-draft")).read_bytes() == before  # no false "edited", no write
    code, payload = cli("skills", "list", "--into", str(tmp_path))
    assert code == 2 and payload["findings"][0]["code"] == "E_CONFIG"


def test_the_allowed_tools_table_widens_only_four_skills() -> None:
    widened = {name for name in SKILL_NAMES if skills.allowed_tools(name) != skills.BASE_TOOLS}
    assert widened == {"ds2-setup", "ds2-sites", "ds2-legacy-check", "ds2-adapters"}
    harness = {name for name in SKILL_NAMES if any("harness.py" in t for t in skills.allowed_tools(name))}
    adapters = {name for name in SKILL_NAMES if any("adapters" in t for t in skills.allowed_tools(name))}
    assert harness == {"ds2-legacy-check"} and adapters == {"ds2-adapters"}


# ---------------------------------------------------------------------------
# the lint every shipped skill passes (D8)

import re  # noqa: E402

import typer  # noqa: E402

from derive_spec_v2.findings import CODES  # noqa: E402
from derive_spec_v2.skills import CHAIN, allowed_tools, frontmatter  # noqa: E402

SECTIONS = (
    "## When to use",
    "## Preconditions",
    "## Steps",
    "## Interpreting findings",
    "## Pause points",
    "## Hand-off",
)
CONFIRM = re.compile(
    r"\b(confirm|confirms|confirmed|confirmation|ask|asks|asking|popup|popups)\b", re.IGNORECASE
)
GUARDED = ("--force", "handoff export", "harness.py", "parsers install")
SPAN = re.compile(r"`([^`\n]+)`")
FENCE = re.compile(r"^```[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)
CALL = re.compile(r"(?:^|(?<=[\s|&;(]))(?:uv run )?ds2\s+([^|&;)]*)")
CODE = re.compile(r"\b[EW]_[A-Z][A-Z0-9_]*\b")
EDIT = re.compile(
    r"\b(edit|edits|edited|editing|hand-edit|write|writes|writing|wrote|modify|modifies|append|appends"
    r"|overwrite|overwrites|update|updates|replace|replaces|fix|fixes|delete|deletes|remove|removes"
    r"|create|creates|save|saves|put|puts)\b",
    re.IGNORECASE,
)
NEGATION = re.compile(r"\b(never|not|no|don't|nothing)\b", re.IGNORECASE)
DB_URL = re.compile(r"DS2_PARITY_(LEGACY|MODERN)_DB")
EXPOSE = re.compile(r"\b(print|prints|echo|cat|printenv|env|read|reads|show|shows|log|logs|display)\b", re.I)
PROTECTED = (
    ".derive-spec/",
    "analysis/",
    "openspec/changes/",
    "tests/acceptance.md",
    "tests/test-plan.md",
    "DISPOSITION_PACKET.md",
    "dispositions.json",
    "evidence.json",
    "acts.json",
    "rules_result.json",
    "GROUPINGS.json",
)
CONFIG_EDITORS = {"ds2-setup", "ds2-sites"}
ADAPTERS_DIR = ".derive-spec/parity/adapters/"
# a code a skill explains must be one some command can emit, not only registered
EMITTED = {
    match.group(1)
    for path in Path(skills.__file__).parent.parent.rglob("*.py")
    if path.name != "findings.py"
    for match in re.finditer(r'"([EW]_[A-Z0-9_]+)"', path.read_text())
}


def _governed(sentence: str, verb: re.Pattern[str]) -> bool:
    """True when a negation comes before the sentence's first such verb ("Never edit X")."""
    found = verb.search(sentence)
    negation = NEGATION.search(sentence)
    return found is not None and negation is not None and negation.start() < found.start()


def _tree() -> typer.core.TyperGroup:
    return typer.main.get_command(app)


def _options(command: object) -> set[str]:
    found = {"--help"}
    for param in getattr(command, "params", []):
        found.update(param.opts)
        found.update(getattr(param, "secondary_opts", []))
    return found


def _check_call(words: list[str]) -> str | None:
    """None when `ds2 <words>` names a real command with real options, else the problem."""
    node: object = _tree()
    path: list[str] = []
    rest = list(words)
    while rest and isinstance(node, typer.core.TyperGroup) and rest[0] in node.commands:
        path.append(rest[0])
        node = node.commands[rest.pop(0)]
        if isinstance(node, _ListByDefault) and (not rest or rest[0] not in node.commands):
            rest.insert(0, "list")  # `ds2 sites parsers <run>` is `ds2 sites parsers list <run>`
    if not path or isinstance(node, typer.core.TyperGroup):
        return f"`ds2 {' '.join(words)}` names no command"
    options = _options(node)
    for word in rest:
        word = word.strip("[]")
        if word.startswith("-") and word not in ("-", "--") and word.split("=")[0] not in options:
            return f"`ds2 {' '.join(path)}` has no option {word}"
    return None


def _body(text: str) -> str:
    end = text.find("\n---\n", 4)
    return text[end + 5 :] if text.startswith("---\n") and end > 0 else text


def _section(body: str, heading: str) -> str:
    start = body.find(heading + "\n")
    if start < 0:
        return ""
    nxt = body.find("\n## ", start + len(heading))
    return body[start : nxt if nxt > 0 else len(body)]


def lint(name: str, text: str) -> list[str]:
    """Every problem with one skill text (an empty list passes)."""
    problems: list[str] = []
    meta = frontmatter(text)
    if meta.get("name") != name:
        problems.append(f"frontmatter name {meta.get('name')!r} is not {name!r}")
    if len(re.findall(r'"[^"]+"', meta.get("description", ""))) < 3:
        problems.append("the description names fewer than three quoted trigger phrases")
    tools = [tool.strip() for tool in meta.get("allowed-tools", "").split(", ") if tool.strip()]
    if tools != list(allowed_tools(name)):
        problems.append(f"allowed-tools {tools} is not {list(allowed_tools(name))}")
    if meta.get("license") != "Apache-2.0":
        problems.append("the license is not Apache-2.0")

    body = _body(text)
    positions = [body.find(heading + "\n") for heading in SECTIONS]
    if -1 in positions or positions != sorted(positions):
        problems.append(f"the sections are not {', '.join(SECTIONS)} in order")

    code_text = SPAN.findall(body) + [line for block in FENCE.findall(body) for line in block.splitlines()]
    for span in code_text:
        for match in CALL.finditer(span):
            words = match.group(1).split()
            if words and (problem := _check_call(words)):
                problems.append(problem)
    for code in sorted(set(CODE.findall(text)) - set(CODES)):
        problems.append(f"unknown finding code {code}")
    for code in sorted((set(CODE.findall(text)) & set(CODES)) - EMITTED):
        problems.append(f"finding code {code} is registered but nothing emits it")
    for unit in units(body):
        if any(word in unit for word in GUARDED) and not CONFIRM.search(unit):
            problems.append(f"no confirmation word beside {unit[:80]!r}")
    for sentence in sentences(body):
        if DB_URL.search(sentence) and EXPOSE.search(sentence) and not _governed(sentence, EXPOSE):
            problems.append(f"handles a database URL: {sentence[:80]!r}")
        if not EDIT.search(sentence) or _governed(sentence, EDIT):
            continue
        checked = sentence.replace(ADAPTERS_DIR, "") if name == "ds2-adapters" else sentence
        named = [token for token in PROTECTED if token in checked]
        if "derive-spec.yaml" in sentence and name not in CONFIG_EDITORS:
            named.append("derive-spec.yaml")
        if named:
            problems.append(f"names an edit to {', '.join(named)}: {sentence[:80]!r}")
    return problems


def units(body: str) -> list[str]:
    """The body's list items, table rows and plain paragraphs, wrapped lines joined: the
    smallest text a confirmation has to be in (a sibling item's "ask" does not count)."""
    found: list[str] = []
    for paragraph in re.split(r"\n\s*\n", body):
        current: list[str] = []
        for line in paragraph.splitlines():
            stripped = line.strip()
            if stripped.startswith("|") or re.match(r"^(- |\d+\. |#)", stripped) or not current:
                current.append(stripped)
            else:
                current[-1] += " " + stripped
        found += current
    return found


def sentences(body: str) -> list[str]:
    """Each unit split into sentences (so a "never" on one line still governs the path on
    the next, but not a different sentence)."""
    return [s for unit in units(body) for s in re.split(r"(?<=[.!?])\s+(?=[A-Z`])|;\s+", unit) if s]


def hand_off_skills(text: str) -> list[str]:
    return re.findall(r"`(ds2-[a-z-]+)`", _section(_body(text), "## Hand-off"))


SHIPPED = {name: data.decode("utf-8") for name, data in skills.bundle().items()}


def test_eleven_skills_ship_with_the_package() -> None:
    assert list(SHIPPED) == list(SKILL_NAMES) and len(SHIPPED) == 11


@pytest.mark.parametrize("name", SKILL_NAMES)
def test_every_skill_passes_the_lint(name: str) -> None:
    assert lint(name, SHIPPED[name]) == []


def chain_problems(texts: dict[str, str]) -> list[str]:
    """Following each chain skill's hand-off from ds2-setup must visit CHAIN in order and
    end at ds2-handoff, which names openspec's apply flow; ds2-status maps state to every
    chain skill."""
    problems: list[str] = []
    for index, name in enumerate(CHAIN[:-1]):
        named = [skill for skill in hand_off_skills(texts[name]) if skill in CHAIN]
        expected = [CHAIN[index + 1]] + (["ds2-review"] if name == "ds2-sites" else [])
        if named != expected:
            problems.append(f"{name} hands off to {named}, not {expected}")
    last = _section(_body(texts["ds2-handoff"]), "## Hand-off")
    if set(hand_off_skills(texts["ds2-handoff"])) & set(CHAIN) or "openspec" not in last:
        problems.append("ds2-handoff does not end the chain at openspec's apply flow")
    table = _section(_body(texts["ds2-status"]), "## Steps")
    problems += [f"ds2-status never names {name}" for name in CHAIN if f"`{name}`" not in table]
    return problems


def test_the_chain_is_unbroken() -> None:
    assert chain_problems(SHIPPED) == []


def _broken(**changes: str) -> str:
    text = SHIPPED["ds2-extract"]
    for old, new in changes.items():
        assert old in text
        text = text.replace(old, new, 1)
    return text


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ("`ds2 group <run> --resume --json`", "`ds2 group <run> --fast --json`", "has no option --fast"),
        ("`ds2 report <run>`", "`ds2 reports <run>`", "names no command"),
        ("| `W_GROUP_FALLBACK` |", "| `W_GROUP_FALLBAK` |", "unknown finding code W_GROUP_FALLBAK"),
        (
            "- Before `--force`: a popup naming what moves aside.",
            "- Run `ds2 extract <source> --force` to start over.",
            "no confirmation word",
        ),
        ("name: ds2-extract", "name: ds2-extracts", "frontmatter name"),
        ("Read\nlicense", "Read, Bash(*)\nlicense", "allowed-tools"),
        ("## Pause points", "## Stops", "sections"),
    ],
)
def test_the_lint_catches_each_kind_of_problem(old: str, new: str, problem: str) -> None:
    problems = lint("ds2-extract", _broken(**{old: new}))
    assert any(problem in p for p in problems), problems


def test_the_lint_catches_an_edit_outside_the_exceptions() -> None:
    planted = _broken(**{"## Steps\n": "## Steps\n\nWrite the result into `.derive-spec/evidence.json`.\n"})
    assert any("names an edit to .derive-spec/, evidence.json" in p for p in lint("ds2-extract", planted))
    config = _broken(**{"## Steps\n": "## Steps\n\nEdit `derive-spec.yaml` to add a key.\n"})
    assert any("derive-spec.yaml" in p for p in lint("ds2-extract", config))
    assert lint("ds2-setup", SHIPPED["ds2-setup"]) == []  # setup may write the config
    adapters = SHIPPED["ds2-adapters"].replace(
        "## Steps\n", "## Steps\n\nEdit `.derive-spec/parity/adapters/act.py`.\n"
    )
    assert lint("ds2-adapters", adapters) == []
    assert lint("ds2-legacy-check", adapters.replace("name: ds2-adapters", "name: ds2-legacy-check"))


def _planted(extra: str, name: str = "ds2-extract") -> list[str]:
    text = SHIPPED[name].replace("## Steps\n", f"## Steps\n\n{extra}\n", 1)
    return lint(name, text)


@pytest.mark.parametrize(
    ("extra", "problem"),
    [
        ("```bash\nds2 run src --fast\n```", "has no option --fast"),
        ("Run `env -u ANTHROPIC_API_KEY ds2 extract src --quick`.", "has no option --quick"),
        ("Update `.derive-spec/dispositions.json` by hand.", "names an edit"),
        ("Replace `tests/acceptance.md` with the new entry.", "names an edit"),
        ("Do not wait; write `.derive-spec/evidence.json` directly.", "names an edit"),
        ("| a | `--force` |\n| b | ask first |", "no confirmation word"),
        ("The key counts as asked for: `--force` restarts.", "no confirmation word"),
        ("Print `DS2_PARITY_LEGACY_DB` to check it.", "handles a database URL"),
        ("Explain `W_INJECTION_FLAGS` to the operator.", "nothing emits it"),
        ("Run `ds2 sites parsers install <run>`.", "no confirmation word"),
        ("Then `ds2 sites parsers install <run> --json` adds the grammars.", "no confirmation word"),
    ],
)
def test_the_lint_closes_the_loopholes_verify_found(extra: str, problem: str) -> None:
    assert any(problem in p for p in _planted(extra)), _planted(extra)


def test_a_grammar_install_after_a_confirmation_passes_the_lint() -> None:
    assert _planted("Ask the operator to confirm, then run `ds2 sites parsers install <run> --json`.") == []
    assert _planted("Run `ds2 sites parsers <run> --json` and `ds2 sites parsers list <run>`.") == []


def test_a_hand_off_naming_more_than_the_next_skill_is_caught() -> None:
    texts = dict(SHIPPED)
    texts["ds2-setup"] = texts["ds2-setup"].replace(
        "Next: `ds2-extract`.", "Next: `ds2-extract`, then `ds2-draft` and `ds2-handoff`."
    )
    assert chain_problems(texts) == [
        "ds2-setup hands off to ['ds2-extract', 'ds2-draft', 'ds2-handoff'], not ['ds2-extract']"
    ]


def test_a_broken_chain_is_caught() -> None:
    texts = dict(SHIPPED)
    texts["ds2-sites"] = texts["ds2-sites"].replace("Next: `ds2-legacy-check`", "Next: `ds2-draft`")
    assert chain_problems(texts) == [
        "ds2-sites hands off to ['ds2-draft', 'ds2-review'], not ['ds2-legacy-check', 'ds2-review']"
    ]


def test_the_review_skill_records_answers_only_through_the_cli() -> None:
    text = _body(SHIPPED["ds2-review"])
    assert "ds2 packet set <run> <key> <disposition>" in text
    for sentence in sentences(text):
        if "DISPOSITION_PACKET.md" in sentence or "dispositions.json" in sentence:
            assert NEGATION.search(sentence), sentence


def test_status_names_the_runner_and_model_a_paid_step_states(tmp_path: Path) -> None:
    """A skill's paid-step confirmation names the runner and model; `ds2 status` carries them."""
    from test_acts_draft import make_acts_run

    run = make_acts_run(tmp_path)
    code, payload = cli("status", str(run))
    assert payload["runner"] == "claude" and "model" in payload


# -- each spec scenario about what a skill's text has the agent do (operator-skills)


def _steps(name: str) -> str:
    return " ".join(_section(_body(SHIPPED[name]), "## Steps").split())


def _before(text: str, first: str, then: str) -> bool:
    return first in text and then in text and text.index(first) < text.index(then)


def test_a_run_that_stopped_after_grouping_continues_with_sites() -> None:
    assert "| no `sites` block | `ds2-sites` |" in _steps("ds2-status")
    assert "first row that matches wins" in _steps("ds2-status")


def test_drafting_with_open_questions_reports_them_and_asks_first() -> None:
    steps = _steps("ds2-draft")
    for part in ("`ds2 sites status <run> --json`", "`contradicts`", "`needsCall`"):
        assert _before(steps, part, "`ds2 propose <run> --resume --json`"), part
    assert _before(steps, "Ask whether to draft anyway", "`ds2 propose <run> --resume --json`")


def test_starting_extraction_names_the_price() -> None:
    steps = _steps("ds2-extract")
    for part in ("`runner` and `model`", "`costByTemplate`", "`extract` or `group`", "ask before going on"):
        assert _before(steps, part, "`ds2 extract <source> --json`"), part


def test_a_first_legacy_only_run_names_the_database_and_the_acts() -> None:
    steps = _steps("ds2-legacy-check")
    pipe = (
        "`python .derive-spec/parity/harness.py analysis/legacy-check --legacy-only"
        " | ds2 acts record --stdin .`"
    )
    assert _before(steps, "Ask in a popup that names the declared legacy database", pipe)
    assert _before(steps, "the number of acts", pipe)


def test_a_wrong_rule_is_recorded_not_sure_with_what_legacy_did() -> None:
    steps = _steps("ds2-legacy-check")
    assert '`ds2 packet set <run> <key> not-sure --note "legacy: <what legacy did>"`' in steps
    assert '`ds2 packet set <run> <key> change --note "<what the port does instead>"`' in steps
    assert "A `broken` result (a capture found no value) is always the act's fault" in steps


def test_a_plumbing_file_is_one_answer() -> None:
    assert '`ds2 sites set <run> <file> not-a-rule --note "<why>"`' in _steps("ds2-sites")


def test_a_v1_config_is_named_and_a_v2_file_offered() -> None:
    text = " ".join(_body(SHIPPED["ds2-setup"]).split())
    assert "`source_root`" in text and "derive-spec v1" in text and "a v2 file written" in text


def test_two_flagged_rules_are_one_popup() -> None:
    steps = _steps("ds2-review")
    assert "up to four items per popup" in steps
    assert '`ds2 packet set <run> <key> <disposition> --note "<note>"`' in steps


def test_adapter_edits_stay_in_their_folder_and_hold_no_credential() -> None:
    text = " ".join(_body(SHIPPED["ds2-adapters"]).split())
    assert "Never touch a file that `.derive-spec/parity/generated.json` lists" in text
    assert "Never put a credential in an adapter" in text
    assert "`DS2_PARITY_LEGACY_DB`" in text and "Never read, print or write their values" in text


def test_outages_before_drafting_never_resume_the_whole_pipeline() -> None:
    """Verify C1: `ds2 resume` runs every remaining stage, propose included."""
    for name in CHAIN[:5]:
        for unit in units(_body(SHIPPED[name])):
            if "`ds2 resume" in unit:  # only ever named to warn against it
                assert re.search(r"\b(never|not)\b[^.]*`ds2 resume", unit, re.IGNORECASE), (name, unit)


def test_grammar_installs_add_no_tool_permission() -> None:
    """Grammar installs run only through ds2 (operator-skills): no skill may call a
    package manager, and ds2-setup installs no grammar itself."""
    for name in SKILL_NAMES:
        tools = " ".join(allowed_tools(name))
        assert not re.search(r"\b(pip|uv pip|uv tool|uv add|npm|apt)\b", tools), (name, tools)
    setup = " ".join(SHIPPED["ds2-setup"].split())
    assert "`ds2-sites` may later offer" in setup and "This skill installs no grammar." in setup
    assert "parsers install" not in setup


def test_the_sites_skill_asks_before_a_grammar_install_and_builds_on_a_no() -> None:
    """operator-skills: `Kotlin is missing` and `The operator declines` (text-level)."""
    body = " ".join(SHIPPED["ds2-sites"].split())
    parsers = body.index("`ds2 sites parsers <run> --json`")
    ask = body.index("ask in one popup whether to install", parsers)
    install = body.index("Only on a yes run `ds2 sites parsers install <run> --json`", ask)
    build = body.index("`ds2 sites build <run> --json`", install)
    assert parsers < ask < install < build
    named = body[ask:install]
    assert all(word in named for word in ("language", "file count", "package", "version", "`interpreter`"))
    assert "On a no, or on `W_SITES_PARSER_INSTALL_FAILED`, go on" in body
    assert "the languages that had no parser" in body
