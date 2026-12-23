"""Retell SQL Flow as the steps a person would describe."""

from dataclasses import dataclass, field
from itertools import groupby

from sqlpvi.models import MapBlock, Report, SqlFlowNode

SOURCES = {"Scan", "CTE", "Subquery"}
# "{0}" is the table the step is about.
TEXTS = {
    "Scan": "Read the rows of {0}.",
    "CTE": "Take the rows of {0}, made above.",
    "Subquery": "Take the rows of {0}, made above.",
    "Join": "Attach the matching rows of {0}.",
    "Join LEFT": "Attach the matching rows of {0}. Rows without a match in {0} stay too.",
    "Join RIGHT": "Attach the rows of {0}. Every row of {0} stays, even without a match.",
    "Join FULL": "Attach the rows of {0}. Rows without a match stay on both sides.",
    "Join CROSS": "Pair every row so far with every row of {0}.",
    "Filter": "Keep only the rows that meet the condition.",
    "Filter HAVING": "Keep only the groups that meet the condition.",
    "Aggregate": "Treat all rows as one group and calculate a single row.",
    "Aggregate GROUP": "Gather rows with the same value and calculate one row per group.",
    "Window": "Calculate a value for each row by looking at related rows.",
    "Project": "Keep only the columns to output.",
    "Distinct": "Remove duplicate rows.",
    "Sort": "Put the rows in order.",
    "Limit": "Keep only the first rows.",
    "Offset": "Skip the first rows.",
    "Union": "Stack the two results on top of each other.",
    "Intersect": "Keep only the rows found in both results.",
    "Except": "Remove the rows found in the second result.",
}
JOIN_WITHOUT_NAME = "Put matching rows of the two inputs side by side."
EXISTS = "A row stays only if {0} has a row that the subquery finds."
NOT_EXISTS = "A row is dropped if the subquery finds any row in {0}."
OTHER_CONDITIONS = "Rows that fail the other conditions are dropped too."


@dataclass
class Step:
    node: SqlFlowNode
    number: int = 0
    text: str = ""
    name: str = ""
    # SQL Flow nodes this step also tells about.
    merged: list[str] = field(default_factory=list)
    inputs: list[int] = field(default_factory=list)
    notes: list[tuple[str, str]] = field(default_factory=list)
    final: bool = False


@dataclass
class StepGroup:
    block: MapBlock | None
    steps: list[Step]
    compares_outer: bool
    tables: str = ""


def _name(node: SqlFlowNode) -> str:
    return node.detail.split(" AS ")[0]


def _text(node: SqlFlowNode, name: str) -> str:
    words = node.detail.split()[:2]
    if node.operation == "Join" and not name:
        return JOIN_WITHOUT_NAME
    if node.operation == "Join" and node.detail.startswith(","):
        words = ["CROSS"]
    special = (f"{node.operation} {word}" for word in words)
    key = next((key for key in special if key in TEXTS), node.operation)
    return TEXTS.get(key, "")


def _exists_notes(report: Report) -> dict[str, tuple[str, str]]:
    """Subquery blocks that alone decide whether a row stays."""
    notes = {}
    table_map = report.table_map
    for condition in table_map.conditions if table_map else []:
        for prefix, text in (("NOT EXISTS", NOT_EXISTS), ("EXISTS", EXISTS)):
            if (
                condition.clause == "WHERE"
                and condition.text.startswith(prefix)
                and len(condition.queries) == 1
            ):
                block = condition.queries[0]
                names = [t.name for t in table_map.tables if t.block == block]
                notes[block] = (text, ", ".join(names))
    return notes


def build_steps(report: Report) -> list[StepGroup]:
    nodes = {node.id: node for node in report.flow.nodes}
    blocks = {b.id: b for b in report.table_map.blocks} if report.table_map else {}
    exists = _exists_notes(report)
    users: dict[str, int] = {}
    for node in nodes.values():
        for source in node.inputs:
            users[source] = users.get(source, 0) + 1
    # Which node tells the story of a merged one, and what that one read itself.
    told_by: dict[str, str] = {}
    names: dict[str, str] = {}
    for node in nodes.values():
        for position, source in enumerate(node.inputs):
            other = nodes[source]
            if users[source] != 1 or other.block != node.block:
                continue
            if node.operation == "Join" and position == 1:
                if other.operation in SOURCES and (
                    other.operation != "Scan" or not other.inputs
                ):
                    told_by[source] = node.id
                    names[node.id] = _name(other)
            elif (
                # A subquery inside an expression; one in FROM starts the block.
                other.operation == "Subquery"
                and node.operation not in SOURCES
                and (position or node.operation != "Join")
                and other.detail.startswith(("SELECT", "WITH", "("))
            ):
                told_by[source] = node.id
        if (
            node.operation == "Project"
            and node.block in exists
            and node.inputs
            and users.get(node.id) == 1
        ):
            told_by[node.id] = node.inputs[0]
        if (
            node.operation == "Project"
            and node.detail.startswith("LATERAL")
            and node.inputs
            and nodes[node.inputs[0]].inputs
        ):
            # Only a wrapper: the subquery inside already tells everything.
            told_by[node.inputs[0]] = node.id
            told_by[node.id] = nodes[node.inputs[0]].inputs[0]

    def teller(node_id: str) -> str:
        while node_id in told_by:
            node_id = told_by[node_id]
        return node_id

    steps = {
        node.id: Step(node, name=names.get(node.id, ""))
        for node in nodes.values()
        if node.id not in told_by
    }
    for number, step in enumerate(steps.values(), 1):
        step.number = number
        step.final = teller(report.flow.root) == step.node.id
        if step.node.operation in SOURCES:
            step.name = _name(step.node)
        step.text = _text(step.node, step.name)
    for node in nodes.values():
        step = steps[teller(node.id)]
        if node.id in told_by:
            step.merged.append(node.id)
        for source in node.inputs:
            before = steps[teller(source)]
            if before is not step and before.number not in step.inputs:
                step.inputs.append(before.number)
            if node.operation == "Subquery" and nodes[source].block in exists:
                step.notes.append(exists[nodes[source].block])
    for step in steps.values():
        step.inputs.sort()
        if step.inputs == [step.number - 1]:
            step.inputs = []
    table_map = report.table_map
    conditions = table_map.conditions if table_map else []
    for step in steps.values():
        if step.notes:
            # The notes already tell what those conditions do.
            count = sum(
                c.block == step.node.block and c.clause == "WHERE" for c in conditions
            )
            step.text = OTHER_CONDITIONS if count > len(step.notes) else ""
    tables = table_map.tables if table_map else []
    lookups = report.table_map.lookups if report.table_map else {}
    outside = {
        ref.scope
        for ref in report.references
        if ref.kind == "COLUMN"
        and len(ref.candidates) == 1
        and ref.candidates[0] not in lookups.get(ref.scope, {})
    }
    return [
        StepGroup(
            blocks.get(block),
            list(group),
            block in outside,
            ", ".join(table.name for table in tables if table.block == block),
        )
        for block, group in groupby(steps.values(), key=lambda step: step.node.block)
    ]
