"""Collect the FROM items, joins, and conditions the table diagram shows."""

from collections import Counter
from collections.abc import Iterator

from sqlglot import exp

from sqlpvi.models import MapBlock, MapCondition, MapJoin, MapTable, TableMap
from sqlpvi.parser import source_range

CLAUSES = {
    exp.Where: "WHERE",
    exp.Having: "HAVING",
    exp.Join: "JOIN",
    exp.Order: "ORDER BY",
    exp.Group: "GROUP BY",
    exp.From: "FROM",
    exp.Select: "SELECT",
}


def _conjuncts(condition: exp.Expression) -> Iterator[exp.Expression]:
    pending = [condition]
    while pending:
        node = pending.pop()
        if isinstance(node, exp.Paren):
            pending.append(node.this)
        elif isinstance(node, exp.And):
            pending.extend((node.expression, node.this))
        else:
            yield node


def _join_kind(join: exp.Join) -> str:
    relation = join.this
    if (
        isinstance(relation, exp.Lateral)
        and relation.args.get("cross_apply") is not None
    ):
        return "CROSS APPLY" if relation.args["cross_apply"] else "OUTER APPLY"
    words = [
        str(join.args.get(key) or "").upper() for key in ("method", "side", "kind")
    ]
    if not any(words) and not join.args.get("on") and not join.args.get("using"):
        return ","
    return " ".join([*filter(None, words), "JOIN"])


def _place(node: exp.Expression) -> str:
    """Where an unnamed subquery stands, such as WHERE NOT EXISTS."""
    words = []
    if isinstance(node, (exp.Exists, exp.In)):
        words.append("EXISTS" if isinstance(node, exp.Exists) else "IN")
        outside = node.parent
        while isinstance(outside, exp.Paren):
            outside = outside.parent
        if isinstance(outside, exp.Not):
            words.insert(0, "NOT")
    while node is not None and type(node) not in CLAUSES:
        node = node.parent
    return " ".join([*filter(None, [CLAUSES.get(type(node))]), *words])


class _Titles:
    """What the query calls each scope; UNION operands share one name."""

    def __init__(self) -> None:
        self._known: dict[int, tuple[str, str, str]] = {}

    def of(self, query: exp.Expression) -> tuple[str, str, str]:
        passed = []
        node = query
        while id(node) not in self._known:
            passed.append(id(node))
            parent = node.parent
            if parent is None:
                title = ("MAIN", "", "")
            elif isinstance(parent, exp.CTE):
                title = ("CTE", parent.alias, "")
            elif isinstance(parent, (exp.Subquery, exp.Lateral)) and parent.alias:
                title = ("SUBQUERY", parent.alias, "")
            elif isinstance(parent, (exp.Subquery, exp.SetOperation)):
                node = parent
                continue
            else:
                title = ("SUBQUERY", "", _place(parent))
            break
        else:
            title = self._known[id(node)]
        self._known.update(dict.fromkeys(passed, title))
        return title


def build_table_map(
    scopes: list,
    visible: dict[int, list],
    layouts: dict[int, tuple],
    lookups: dict[str, list],
    reference_ids: dict[int, tuple[str, str]],
    dialect: str,
) -> TableMap:
    """`reference_ids` maps a column to its reference and to the scope that owns it."""
    scope_ids = {id(scope): f"scope-{number}" for number, scope in enumerate(scopes)}
    result = TableMap()
    table_ids: dict[int, str] = {}
    titles = _Titles()
    title_of: dict[str, tuple[str, str, str]] = {}
    origins: list[tuple[MapTable, exp.Expression]] = []

    def text(node: exp.Expression) -> str:
        return node.sql(dialect=dialect, comments=False)

    for scope in scopes:
        sources = visible[id(scope)]
        if not sources:
            continue
        block = scope_ids[id(scope)]
        query = scope.expression
        title_of[block] = titles.of(query)
        result.blocks.append(MapBlock(block, *title_of[block]))
        projections = query.expressions if isinstance(query, exp.Select) else []
        all_columns = any(isinstance(item, exp.Star) for item in projections)
        starred = {star.table for star in scope.stars if isinstance(star, exp.Column)}
        for source in sources:
            relation, origin = source.relation, source.origin
            if isinstance(origin, exp.CTE):
                kind, name = "CTE", relation.name
            elif isinstance(origin, exp.Table):
                named = isinstance(relation.this, exp.Identifier)
                kind = "TABLE" if named else "FUNCTION"
                name = (
                    ".".join(text(part) for part in relation.parts)
                    if named
                    else text(relation.this)
                )
            elif origin is not None and origin.is_cte:
                kind, name = "CTE", relation.name
            elif origin is not None:
                kind, name = "SUBQUERY", relation.alias or source.label
            else:
                kind, name = (
                    "FUNCTION",
                    text(relation.this)
                    if isinstance(relation.this, exp.Expression)
                    else text(relation),
                )
            table = MapTable(
                f"table-{len(result.tables)}",
                block,
                kind,
                name,
                relation.alias if relation.alias != name else "",
                all_columns or source.name in starred,
                None,
                source_range(relation),
            )
            table_ids[id(source)] = table.id
            result.tables.append(table)
            if origin is not None and not isinstance(origin, exp.Expression):
                body = origin.expression
                origins.append(
                    (table, body.this if isinstance(body, exp.Lateral) else body)
                )
    # A UNION or a wrapper has no block itself; its first operand carries the title.
    first: dict[int, str] = {}
    for block, title in title_of.items():
        first.setdefault(id(title), block)
    for table, body in origins:
        table.reads = first.get(id(titles.of(body)))
    for scope in scopes:
        sources = visible[id(scope)]
        if not sources:
            continue
        block = scope_ids[id(scope)]
        items, joins = layouts[id(scope)]
        names = [table_ids[id(source)] for source in sources]

        def condition(
            node: exp.Expression, clause: str, join: str | None, block: str = block
        ) -> None:
            for part in _conjuncts(node):
                references = [
                    reference_ids[id(column)][0]
                    for column in part.find_all(exp.Column)
                    if reference_ids.get(id(column), ("", ""))[1] == block
                ]
                queries = [
                    first[id(titles.of(query))]
                    for query in part.walk(prune=lambda n: isinstance(n, exp.Query))
                    if isinstance(query, exp.Query) and id(titles.of(query)) in first
                ]
                result.conditions.append(
                    MapCondition(block, clause, text(part), references, join, queries)
                )

        joined = 0
        for join, start, middle, end in joins:
            entry = MapJoin(
                f"join-{len(result.joins)}",
                block,
                _join_kind(join),
                names[start:middle],
                names[middle:end],
                [name.name for name in join.args.get("using") or []],
                source_range(join),
            )
            result.joins.append(entry)
            joined = max(joined, end)
            if join.args.get("on") is not None:
                condition(join.args["on"], "ON", entry.id)
        for position in range(max(joined, 1), len(items)):
            result.joins.append(
                MapJoin(
                    f"join-{len(result.joins)}",
                    block,
                    "LATERAL",
                    names[:position],
                    [names[position]],
                    [],
                    source_range(items[position]),
                )
            )
        if isinstance(scope.expression, exp.Select):
            for key, clause in (("where", "WHERE"), ("having", "HAVING")):
                if scope.expression.args.get(key) is not None:
                    condition(scope.expression.args[key].this, clause, None)
    result.lookups = {
        block: {
            source.label: table_ids[id(source)]
            for source in sources
            if id(source) in table_ids
        }
        for block, sources in lookups.items()
    }
    totals = Counter(id(title) for title in title_of.values())
    seen: Counter = Counter()
    for block in result.blocks:
        title = id(title_of[block.id])
        block.group = first[title]
        if totals[title] > 1:
            seen[title] += 1
            block.part = f"{seen[title]}/{totals[title]}"
    # The main query is analyzed last but read first.
    result.blocks.sort(key=lambda block: block.kind != "MAIN")
    return result
