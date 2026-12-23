"""Render only the report contract; no SQLGlot or vendor plan objects."""

from base64 import b64encode
from dataclasses import dataclass
from functools import cache
from hashlib import sha256
from importlib.resources import files
from pathlib import PureWindowsPath

from jinja2 import Environment, PackageLoader, select_autoescape

from sqlpvi.diagram import Card, Diagram, Edge, build_diagram
from sqlpvi.flow_steps import build_steps
from sqlpvi.models import AstNode, Report, SourceRange


def _ast_ranges(node: AstNode):
    if node.source:
        yield node.source
    for child in node.children:
        yield from _ast_ranges(child)


def range_key(source: SourceRange | None) -> str:
    return f"range-{source.start}-{source.end}" if source else ""


@dataclass
class Editor:
    """The query box of the local page; a saved report has none."""

    sql: str = ""
    vendor: str = "postgres"
    error: str = ""
    # Line, character, and text of the first syntax error.
    place: tuple[int, int, str] | None = None


@cache
def _styles() -> str:
    """The style sheet with its font inside, so a report stays one file."""
    assets = files("sqlpvi").joinpath("assets")
    names = ("pretendard.css", "report.css")
    return "\n".join(assets.joinpath(n).read_text(encoding="utf-8") for n in names)


def _source_chunks(report: Report) -> list[tuple[str, str]]:
    positions = {
        (source.start, source.end)
        for source in _ast_ranges(report.ast)
        if 0 <= source.start < source.end <= len(report.sql)
    }
    chunks = []
    cursor = 0
    for start, end in sorted(positions):
        if start < cursor:
            continue
        chunks.append((report.sql[cursor:start], ""))
        chunks.append((report.sql[start:end], f"range-{start}-{end}"))
        cursor = end
    chunks.append((report.sql[cursor:], ""))
    return chunks


def _links_of(diagram: Diagram, card: Card) -> list[Edge]:
    """Joins of a table, with those a subquery makes to it from inside."""
    return [
        edge
        for zone in diagram.zones
        for part in zone.parts
        for edge in part.edges.values()
        if card.id in (edge.left.id, edge.right.id)
    ]


def render_html(report: Report) -> str:
    return render_page(report)


def render_page(report: Report | None, editor: Editor | None = None) -> str:
    diagram = build_diagram(report) if report else None
    chunks = _source_chunks(report) if report else []
    environment = Environment(
        loader=PackageLoader("sqlpvi", "templates"),
        autoescape=select_autoescape(["html"]),
    )
    css = _styles()
    js = files("sqlpvi").joinpath("assets/report.js").read_text(encoding="utf-8")
    return environment.get_template("report.html").render(
        report=report,
        chunks=chunks,
        diagram=diagram,
        # Every block by id, and the zone of the map that shows it.
        groups_of={b.id: b.group for b in report.table_map.blocks}
        if report and report.table_map
        else {},
        links_of=lambda card: _links_of(diagram, card),
        # Only the file name; it understands both kinds of separators.
        title=PureWindowsPath(report.filename).name if report else "",
        groups=build_steps(report) if report else [],
        editor=editor,
        key=range_key,
        kinds={
            "TABLE": "Table",
            "CTE": "CTE",
            "SUBQUERY": "Subquery",
            "FUNCTION": "Function",
        },
        css=css,
        js=js,
        css_hash=b64encode(sha256(css.encode("utf-8")).digest()).decode("ascii"),
        js_hash=b64encode(sha256(js.encode("utf-8")).digest()).decode("ascii"),
    )
