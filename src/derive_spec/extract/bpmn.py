"""Activiti BPMN 2.0 extractor: processes are ``workflow`` entry points, service tasks are delegate refs.

A ``*.bpmn20.xml``/``*.bpmn`` file yields one symbol per process (kind ``process``, id ``bpmn:process:<id>``)
whose attrs list the service tasks: ``{"id", "name", "class" | "delegate"}``. ``index/link.py`` turns those
into ``delegates`` edges to the delegate's ``execute`` method (activiti:class FQN or delegateExpression
``${bean}`` → named bean → class). ncr-era apps deploy Activiti from XML only (no annotations), so the
extractor is the only place these call paths exist.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from derive_spec.index import EntryPoint, Index, Symbol


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _line_of(path: Path, task_id: str) -> int | None:
    if not task_id:
        return None
    from derive_spec import textio

    needle = f'id="{task_id}"'
    for no, line in enumerate(textio.read_lines(path), start=1):
        if needle in line:
            return no
    return None


def _activiti_attr(el: ET.Element, name: str) -> str | None:
    for key, value in el.attrib.items():
        if _local(key) == name and ":" in key:
            return value
    return None


def extract(path: Path, rel: str) -> Index | None:
    if not (path.suffix.lower() == ".bpmn" or path.name.endswith(".bpmn20.xml")):
        return None
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return None
    if _local(root.tag) != "definitions":
        return None
    idx = Index(meta={"extract": "bpmn", "file": rel})
    for proc in root.iter():
        if _local(proc.tag) != "process":
            continue
        pid = proc.attrib.get("id")
        if not pid:
            continue
        tasks = []
        for el in proc.iter():
            if _local(el.tag) != "serviceTask":
                continue
            task = {"id": el.attrib.get("id", ""), "name": el.attrib.get("name", "")}
            cls = _activiti_attr(el, "class")
            expr = _activiti_attr(el, "delegateExpression")
            if cls:
                task["class"] = cls
            if expr:
                task["delegate"] = expr.strip().removeprefix("${").removesuffix("}")
            if "class" in task or "delegate" in task:
                # stdlib ET reports no line numbers; locate `id="..."` textually so links to two tasks
                # of one process still get distinct edge lines (the link dedupe keys on file+line).
                task["line"] = _line_of(path, task["id"]) or 1
                tasks.append(task)
        sym = Symbol(
            id=f"bpmn:process:{pid}",
            file=rel,
            lang="xml",
            kind="process",
            name=proc.attrib.get("name") or pid,
            start=1,
            end=1,
            names=[f"process:{pid}", pid],
            attrs={"process_id": pid, "service_tasks": tasks},
        )
        idx.symbols.append(sym)
        idx.entrypoints.append(
            EntryPoint(
                id=f"workflow:{pid}",
                kind="workflow",
                symbol=sym.id,
                attrs={"process": proc.attrib.get("name") or pid},
            )
        )
    return idx
