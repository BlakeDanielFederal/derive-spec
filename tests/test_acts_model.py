"""Act models, mechanical checks, the store and the act hash (group 1)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from derive_spec_v2.acts import act_hash, acts_path, load_acts, write_acts
from derive_spec_v2.acts.checks import MAX_ACT_BYTES, check_act, check_mutation, path_problem
from derive_spec_v2.models.acts import Act, ActsFile, DraftedActs, stored
from derive_spec_v2.models.rules import RuleCard


def step(id: str = "s1", **over: object) -> dict:
    return {"id": id, "method": "post", "path": "/api/users", "compare": True, **over}


def act(**over: object) -> dict:
    return {"key": "RULE-018", "steps": [step()], **over}


def rule(source: str = "app/views.py:2-4", also: list[str] | None = None) -> RuleCard:
    return RuleCard(
        name="Duplicate email is rejected",
        category="Validation",
        priority="P1",
        source=source,
        plainEnglish="x",
        given="g",
        when="w",
        then="t",
        confidence="High",
        ruleId="RULE-018",
        alsoCited=also or [],
    )


def test_a_minimal_act_validates_and_upper_cases_its_method() -> None:
    assert Act.model_validate(act()).steps[0].method == "POST"


@pytest.mark.parametrize(
    "bad",
    [
        act(steps=[]),
        act(steps=[step(f"s{i}") for i in range(13)]),
        act(steps=[step("a"), step("a")]),
        act(steps=[step(compare=False)]),
        act(steps=[step("1bad")]),
        act(steps=[step(method="FETCH")]),
        act(expect=[{"at": "s1.status", "op": "equals", "value": 1}] * 9),
        act(expect=[{"at": "s1.status", "op": "matches", "value": 1}]),
        act(params={"a": 1}, cases=[{"id": f"c{i}"} for i in range(7)]),
        act(params={"a": 1}, cases=[{"id": "c"}, {"id": "c"}]),
        act(params={"a": 1}, cases=[{"id": "c", "params": {"b": 2}}]),
        act(mutation={"file": "a.py", "line": 0, "before": "x", "after": "y"}),
        act(mutation={"file": "a.py", "line": 1, "before": "", "after": "y"}),
    ],
)
def test_bounds_are_enforced(bad: dict) -> None:
    with pytest.raises(ValidationError):
        Act.model_validate(bad)


def test_twelve_steps_eight_expectations_six_cases_are_allowed() -> None:
    Act.model_validate(
        act(
            steps=[step(f"s{i}") for i in range(12)],
            expect=[{"at": "s1.status", "op": "equals", "value": 1}] * 8,
            params={"a": 1},
            cases=[{"id": f"c{i}", "params": {"a": i}} for i in range(6)],
        )
    )


def test_a_hand_entry_needs_no_steps() -> None:
    hand = Act.model_validate({"key": "RULE-028", "hand": "needs a token signed with the server's secret"})
    assert hand.is_hand and stored(hand) == {"key": "RULE-028", "hand": hand.hand}


def test_an_empty_reply_fails_for_the_missing_acts_field() -> None:
    with pytest.raises(ValidationError) as excinfo:
        DraftedActs.model_validate({})
    assert excinfo.value.errors()[0]["loc"] == ("acts",)


def test_stored_form_keeps_json_alias_and_drops_empty_fields() -> None:
    entry = stored(Act.model_validate(act(steps=[step(json={"a": 1}, capture={"t": "body.t"})])))
    assert entry["steps"][0] == {
        "id": "s1",
        "method": "POST",
        "path": "/api/users",
        "json": {"a": 1},
        "capture": {"t": "body.t"},
        "compare": True,
    }
    assert set(entry) == {"key", "steps"}


@pytest.mark.parametrize(
    "path",
    [
        "api/users",
        "//evil.test/x",
        "https://example.test/api",
        "/a\\b",
        "/a\nb",
        "{{url}}",
        "/x?next=http://y/",
    ],
)
def test_paths_that_could_leave_the_system_are_refused(path: str) -> None:
    assert path_problem(path)
    assert check_act(Act.model_validate(act(steps=[step(path=path)])))


def test_relative_paths_with_references_pass() -> None:
    assert path_problem("/api/articles/{{slug}}?limit=1") is None
    assert check_act(Act.model_validate(act())) is None


def test_an_oversized_act_is_refused() -> None:
    big = Act.model_validate(act(steps=[step(json={"blob": "x" * (MAX_ACT_BYTES + 1)})]))
    assert "bytes" in (check_act(big) or "")


def legacy(tmp_path: Path) -> Path:
    root = tmp_path / "legacy"
    (root / "app").mkdir(parents=True)
    (root / "app" / "views.py").write_bytes(
        b"def register():\n    user = find()\n    if user is not None:\n"
        b"        raise Dup()\n    caf\xe9 = 1\n"
    )
    (root / "app" / "twice.py").write_text("x = a == b == c\n")
    return root


def mutated(**over: object) -> Act:
    mutation = {"file": "app/views.py", "line": 3, "before": "is not None", "after": "is None", **over}
    return Act.model_validate(act(mutation=mutation))


def test_a_mutation_on_a_cited_line_is_kept(tmp_path: Path) -> None:
    assert check_mutation(mutated(), rule(), legacy(tmp_path)) is None


def test_a_mutation_in_an_also_cited_range_is_kept(tmp_path: Path) -> None:
    assert check_mutation(mutated(), rule("app/other.py:1-2", ["app/views.py:3-3"]), legacy(tmp_path)) is None


@pytest.mark.parametrize(
    ("over", "said"),
    [
        ({"line": 5}, "outside the rule's citation"),
        ({"file": "../outside.py"}, "not inside the legacy root"),
        ({"file": "/etc/passwd"}, "not inside the legacy root"),
        ({"file": "app/../app/views.py", "line": 90}, "outside the rule's citation"),
        ({"before": "is missing"}, "occurs 0 times"),
        ({"after": "is not None"}, "equals the text"),
    ],
)
def test_a_mutation_that_does_not_match_is_dropped(tmp_path: Path, over: dict, said: str) -> None:
    assert said in (check_mutation(mutated(**over), rule(), legacy(tmp_path)) or "")


def test_text_must_occur_exactly_once(tmp_path: Path) -> None:
    twice = mutated(file="app/twice.py", line=1, before="==", after="!=")
    assert "occurs 2 times" in (check_mutation(twice, rule("app/twice.py:1-1"), legacy(tmp_path)) or "")


def test_a_file_that_is_not_utf8_is_read_with_replacement(tmp_path: Path) -> None:
    odd = mutated(line=5, before="= 1", after="= 2")
    assert check_mutation(odd, rule("app/views.py:1-5"), legacy(tmp_path)) is None


def test_a_missing_line_is_reported(tmp_path: Path) -> None:
    assert "does not exist" in (
        check_mutation(mutated(line=40), rule("app/views.py:1-99"), legacy(tmp_path)) or ""
    )


def test_no_mutation_is_fine(tmp_path: Path) -> None:
    assert check_mutation(Act.model_validate(act()), rule(), legacy(tmp_path)) is None


def test_act_hash_ignores_key_order_and_is_empty_for_hand_acts() -> None:
    entry = stored(Act.model_validate(act(expect=[{"at": "s1.status", "op": "equals", "value": 422}])))
    shuffled = json.loads(json.dumps(dict(reversed(list(entry.items())))))
    assert act_hash(entry) == act_hash(shuffled) and len(act_hash(entry)) == 64
    assert act_hash({"key": "RULE-028", "hand": "why"}) == "" and act_hash(None) == ""
    changed = {**entry, "expect": [{"at": "s1.status", "op": "equals", "value": 500}]}
    assert act_hash(changed) != act_hash(entry)


def test_the_store_round_trips_and_an_absent_one_is_none(tmp_path: Path) -> None:
    assert load_acts(tmp_path) is None
    entry = stored(Act.model_validate(act()))
    write_acts(acts_path(tmp_path), ActsFile(runId="run-1", acts={"RULE-018": entry}))
    loaded = load_acts(tmp_path)
    assert loaded is not None and loaded.interface == "http" and loaded.acts["RULE-018"] == entry
    acts_path(tmp_path).write_text("{half")
    with pytest.raises(ValueError, match="acts.json"):
        load_acts(tmp_path)


# -- found by verification: locations are checked at draft time (D5) ---------------------------


@pytest.mark.parametrize(
    ("over", "said"),
    [
        ({"expect": [{"at": "s2.status", "op": "equals", "value": 1}]}, "names no step of the act"),
        (
            {"params": {"a": 1}, "cases": [{"id": "c", "expect": [{"at": "nope.body", "op": "exists"}]}]},
            "case 'c': the expectation at 'nope.body'",
        ),
        ({"steps": [step(capture={"t": "user.token"})]}, "capture 't' must read status, body"),
    ],
)
def test_a_location_that_names_nothing_is_refused(over: dict, said: str) -> None:
    assert said in (check_act(Act.model_validate(act(**over))) or "")


def test_well_formed_locations_pass() -> None:
    good = act(
        steps=[
            step(capture={"t": "body.user.token", "n": "headers.X-Next", "s": "status", "i": "body[0].id"})
        ],
        expect=[{"at": "s1.status", "op": "equals", "value": 1}, {"at": "state.users[0]", "op": "exists"}],
    )
    assert check_act(Act.model_validate(good)) is None


# -- add-database-reset-and-act-checks 1 (D8, D9): references and expected values -------------


@pytest.mark.parametrize(
    ("over", "said"),
    [
        (  # RULE-007 in run 4: a token no step captured
            {"steps": [step("reg"), step("upd", headers={"Authorization": "Token {{tok}}"})]},
            "step 'upd' uses {{tok}}, which no parameter or earlier capture provides",
        ),
        (  # a capture used before the step that captures it
            {"steps": [step("a", path="/api/x/{{token}}"), step("b", capture={"token": "body.token"})]},
            "step 'a' uses {{token}}",
        ),
        ({"steps": [step(json={"user": {"tags": ["x", {"n": "{{nested}}"}]}})]}, "uses {{nested}}"),
        ({"steps": [step(body="raw {{missing}} text")]}, "uses {{missing}}"),
    ],
)
def test_a_reference_must_be_provided_before_it_is_used(over: dict, said: str) -> None:
    assert said in (check_act(Act.model_validate(act(**over))) or "")


def test_parameters_and_earlier_captures_are_provided() -> None:
    good = act(
        params={"title": "t"},
        steps=[
            step("reg", capture={"tok": "body.user.token"}, json={"title": "{{title}}"}),
            step("me", path="/api/x/{{tok}}", headers={"Authorization": "Token {{tok}}"}),
        ],
    )
    assert check_act(Act.model_validate(good)) is None


@pytest.mark.parametrize(
    ("over", "said"),
    [
        (  # RULE-052 in run 4
            {
                "expect": [
                    {"at": "s1.headers.access-control-allow-origin", "op": "equals", "value": "{{origin}}"}
                ]
            },
            "the expectation at 's1.headers.access-control-allow-origin' compares against a {{reference}}",
        ),
        ({"expect": [{"at": "s1.body.tags", "op": "in", "value": [["a", "{{t}}"]]}]}, "compares against a"),
        (
            {
                "params": {"a": 1},
                "cases": [{"id": "c", "expect": [{"at": "s1.body", "op": "equals", "value": "{{a}}"}]}],
            },
            "case 'c': the expectation at 's1.body'",
        ),
    ],
)
def test_an_expected_value_may_not_hold_a_reference(over: dict, said: str) -> None:
    assert said in (check_act(Act.model_validate(act(**over))) or "")


def test_braces_that_are_not_a_reference_are_kept() -> None:
    plain = act(expect=[{"at": "s1.body.note", "op": "equals", "value": "{a} and {b}"}])
    assert check_act(Act.model_validate(plain)) is None


def test_a_reference_used_as_a_key_in_an_expected_value_is_refused() -> None:
    keyed = act(expect=[{"at": "s1.body", "op": "equals", "value": {"{{name}}": 1}}])
    assert "compares against a {{reference}}" in (check_act(Act.model_validate(keyed)) or "")
