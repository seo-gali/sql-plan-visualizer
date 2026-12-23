"""Static scope analysis; SQL Flow describes syntax, never execution order."""

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass

from sqlglot import exp
from sqlglot.errors import OptimizeError
from sqlglot.optimizer.scope import Scope, traverse_scope

from sqlpvi.models import (
    QueryScope,
    Reference,
    Report,
    SharedColumns,
    SqlFlow,
    SqlFlowNode,
)
from sqlpvi.parser import (
    AnalysisError,
    ast_model,
    fold_names,
    parse_sql,
    source_range,
)
from sqlpvi.table_map import build_table_map

DETAIL_LENGTH = 240
# A join and the item ranges on its left (start:middle) and right (middle:end).
JoinRange = tuple[exp.Join, int, int, int]


@dataclass
class _Source:
    """One FROM item: how the query names it, and what it reads."""

    name: str
    relation: exp.Expression
    origin: exp.Table | exp.CTE | Scope | None
    shares_name: bool = False

    @property
    def label(self) -> str:
        if self.shares_name:
            return ".".join(part.name for part in self.relation.parts)
        return _exposed_name(self.relation)


def _exposed_name(relation: exp.Expression) -> str:
    if isinstance(relation, exp.Table):
        return relation.alias_or_name
    columns = relation.alias_column_names
    return relation.alias or (columns[0] if len(columns) == 1 else "")


def _from_items(
    query: exp.Expression,
) -> tuple[list[exp.Expression], list[JoinRange]]:
    """FROM items in SQL order, looking inside parenthesized joins."""
    items = []
    joins = []

    def visit(relation, attached):
        start = len(items)
        if isinstance(relation, exp.Final):
            relation = relation.this
        if (
            isinstance(relation, exp.Subquery)
            and not relation.alias
            and not isinstance(relation.this, exp.UNWRAPPED_QUERIES)
        ):
            visit(relation.this, relation.this.args.get("joins"))
        else:
            items.append(relation)
        for join in attached or []:
            middle = len(items)
            visit(join.this, join.this.args.get("joins"))
            joins.append((join, start, middle, len(items)))

    if isinstance(query, exp.Table):
        visit(query, query.args.get("joins"))
    elif isinstance(query, exp.Select) and query.args.get("from_") is not None:
        first = query.args["from_"].this
        visit(
            first, [*(first.args.get("joins") or []), *(query.args.get("joins") or [])]
        )
    if isinstance(query, exp.Select):
        items.extend(query.args.get("laterals") or [])
    return items, joins


def _data_modifying_cte(table: exp.Table) -> exp.CTE | None:
    # SQLGlot reports a CTE that writes data as an ordinary table.
    node = table
    enclosing = set()
    while node.parent is not None:
        node = node.parent
        if isinstance(node, exp.CTE):
            enclosing.add(id(node))
        with_ = node.args.get("with_")
        for cte in reversed(with_.expressions if with_ is not None else []):
            if cte.alias == table.name and id(cte) not in enclosing:
                return cte if isinstance(cte.this, exp.DML) else None
    return None


def _visible_sources(
    scope: Scope, items: list[exp.Expression], writes_data: bool
) -> list[_Source]:
    derived = {id(child.expression): child for child in scope.table_scopes}
    sources = []
    for relation in items:
        if isinstance(relation, exp.Table):
            origin = relation
            if not relation.db:
                named = scope.sources.get(relation.alias_or_name)
                if isinstance(named, Scope):
                    origin = named
                if writes_data:
                    origin = _data_modifying_cte(relation) or origin
        else:
            origin = derived.get(id(relation.unnest()))
        sources.append(_Source(_exposed_name(relation), relation, origin))
    names = Counter(source.name for source in sources)
    seen = set()
    for source in sources:
        # Tables of different schemas may expose one name when neither has an alias.
        source.shares_name = (
            names[source.name] > 1
            and isinstance(source.origin, exp.Table)
            and isinstance(source.relation.this, exp.Identifier)
            and not source.relation.alias
        )
        if source.label in seen or (names[source.name] > 1 and not source.shares_name):
            raise OptimizeError(f"Alias already used: {source.name}")
        seen.add(source.label)
    return sources


def _lookup(
    scope: Scope, visible: dict[int, list[_Source]]
) -> tuple[list[_Source], Scope | None]:
    """Sources a name binds to in this scope, and the scope searched after it."""
    sources = visible.get(id(scope), [])
    if scope.is_udtf and scope.parent is not None:
        # A FROM item sees the items written before it, never itself or later ones.
        siblings = visible.get(id(scope.parent), [])
        position = next(
            (at for at, source in enumerate(siblings) if source.origin is scope),
            len(siblings),
        )
        sources, scope = siblings[:position], scope.parent
    return sources, scope.parent if scope.can_be_correlated else None


def _levels(
    scope: Scope | None, visible: dict[int, list[_Source]]
) -> Iterator[list[_Source]]:
    while scope is not None:
        sources, scope = _lookup(scope, visible)
        yield sources


def _output_names(source: _Source) -> list[str]:
    origin = source.origin
    if isinstance(origin, Scope):
        return origin.outer_columns or origin.expression.named_selects
    if isinstance(origin, exp.CTE):
        returning = origin.this.args.get("returning")
        return origin.alias_column_names or [
            item.alias_or_name for item in (returning.expressions if returning else [])
        ]
    return []


def _column_candidates(
    column: exp.Column, scope: Scope, visible: dict[int, list[_Source]]
) -> tuple[str, list[_Source]]:
    if not column.table:
        sources = next(_levels(scope, visible))
        if len(sources) > 1:
            return "AMBIGUOUS", sources
        # A base table's column existence requires catalog evidence.
        names = _output_names(sources[0]) if sources else []
        if names.count(column.name) == 1 and "*" not in names:
            return "RESOLVED", sources
        return "UNRESOLVED", sources
    for sources in _levels(scope, visible):
        named = [source for source in sources if source.name == column.table]
        if not named:
            continue
        if column.db or column.catalog:
            named = [
                source
                for source in named
                if isinstance(source.origin, exp.Table)
                and column.db == source.origin.db
                and column.catalog == source.origin.catalog
            ]
        if len(named) != 1:
            return "AMBIGUOUS" if named else "UNRESOLVED", named
        if isinstance(named[0].origin, exp.Table):
            return "RESOLVED", named
        names = _output_names(named[0])
        if names.count(column.name) > 1:
            return "AMBIGUOUS", named
        if column.name not in names or "*" in names:
            return "UNRESOLVED", named
        return "RESOLVED", named
    return "UNRESOLVED", []


def _joined_sources(
    column: exp.Column, sources: list[_Source], joins: list[JoinRange]
) -> list[_Source]:
    """An ON condition sees only the items of its own join."""
    ranges = {id(join): (start, end) for join, start, _, end in joins}
    node = column
    while node.parent is not None and not isinstance(node, exp.Query):
        if id(node.parent) in ranges and node.arg_key == "on":
            start, end = ranges[id(node.parent)]
            joined = {id(source) for source in sources[start:end]}
            return [source for source in sources if id(source) in joined]
        node = node.parent
    return sources


def _names_select_item(column: exp.Column, query: exp.Expression) -> bool:
    """GROUP BY may name a SELECT item when no input column has that name."""
    node = column.parent
    while isinstance(
        node, (exp.Paren, exp.Tuple, exp.Rollup, exp.Cube, exp.GroupingSets)
    ):
        node = node.parent
    return (
        isinstance(node, exp.Group)
        and not column.table
        and column.name in query.named_selects
    )


def _shared_columns(
    sources: list[_Source], joins: list[JoinRange]
) -> list[tuple[list[str] | None, list[_Source], list[_Source]]]:
    """USING and NATURAL joins expose one column for both sides."""
    shared = []
    for join, start, middle, end in joins:
        using = join.args.get("using")
        natural = str(join.args.get("method") or "").upper() == "NATURAL"
        if using or natural:
            names = None if natural else [name.name for name in using]
            shared.append((names, sources[start:middle], sources[middle:end]))
    return shared


def _modifiers(query: exp.Expression) -> list[tuple[str, exp.Expression]]:
    return [
        (operation, query.args[key])
        for key, operation in (
            ("order", "Sort"),
            ("offset", "Offset"),
            ("limit", "Limit"),
        )
        if query.args.get(key) is not None
    ]


def _select_operations(query: exp.Select) -> list[tuple[str, exp.Expression]]:
    own = list(
        query.walk(prune=lambda node: node is not query and isinstance(node, exp.Query))
    )
    windows = [
        node
        for node in own
        if isinstance(node, exp.Window) and not isinstance(node.this, exp.Identifier)
    ]
    window_functions = set()
    for window in windows:
        function = window.this
        while isinstance(
            function,
            (exp.Filter, exp.WithinGroup, exp.IgnoreNulls, exp.RespectNulls),
        ):
            function = function.this
        window_functions.add(id(function))
    operations = []
    if query.args.get("where") is not None:
        operations.append(("Filter", query.args["where"]))
    group = query.args.get("group")
    if group is not None or any(
        isinstance(node, exp.AggFunc) and id(node) not in window_functions
        for node in own
    ):
        operations.append(("Aggregate", group if group is not None else query))
    if query.args.get("having") is not None:
        operations.append(("Filter", query.args["having"]))
    operations.extend(("Window", window) for window in windows)
    operations.append(("Project", query))
    if query.args.get("distinct") is not None:
        operations.append(("Distinct", query.args["distinct"]))
    return operations + _modifiers(query)


def _query_operations(query: exp.Expression) -> list[tuple[str, exp.Expression]]:
    if isinstance(query, exp.Subquery):
        return []
    if isinstance(query, exp.Select):
        operations = _select_operations(query)
    elif isinstance(query, exp.SetOperation):
        operations = [(type(query).__name__, query), *_modifiers(query)]
    elif isinstance(query, exp.Table):
        operations = []
    else:
        operations = [("Project", query)]
    # In (SELECT ...) LIMIT 5 the outer clause belongs to the parentheses.
    wrapper = query.parent
    while isinstance(wrapper, exp.Subquery):
        operations.extend(_modifiers(wrapper))
        wrapper = wrapper.parent
    return operations


def _consumer(
    nested: exp.Expression,
    query: exp.Expression,
    operations: list[tuple[str, exp.Expression]],
) -> int:
    """The FROM item or join (by id) or the operation (by position) that reads it."""
    positions = {id(step): at for at, (_, step) in enumerate(operations)}
    names = [operation for operation, _ in operations]
    aggregated = False
    node = nested
    while node.parent is not None and node is not query:
        if id(node) in positions:
            return positions[id(node)]
        if isinstance(node, exp.Table):
            return id(node)
        if isinstance(node.parent, exp.Join) and node.arg_key != "this":
            return id(node.parent)
        aggregated = aggregated or isinstance(node, exp.AggFunc)
        node = node.parent
    if aggregated and "Aggregate" in names:
        return names.index("Aggregate")
    return names.index("Project")


def _relation_name(source: _Source, dialect: str) -> str | None:
    if not isinstance(source.origin, exp.Table):
        return None
    return ".".join(part.sql(dialect=dialect) for part in source.origin.parts)


def _table_sql(table: exp.Table, dialect: str) -> str:
    if table.args.get("joins"):
        table = table.copy()
        table.set("joins", None)
    return table.sql(dialect=dialect, comments=False)


class _FlowBuilder:
    """Adds scopes children first, so each step can name the nodes it reads."""

    def __init__(self, dialect: str) -> None:
        self.dialect = dialect
        self.nodes: list[SqlFlowNode] = []
        self.roots: dict[int, str] = {}
        self._scopes: list[Scope] = []
        self._block = ""
        self._writes: dict[int, str] = {}
        self._texts: dict[int, str] = {}

    def _add(
        self,
        operation: str,
        detail: str,
        inputs: list[str],
        source: exp.Expression | None = None,
    ) -> str:
        node = SqlFlowNode(
            f"flow-{len(self.nodes)}",
            operation,
            detail,
            inputs,
            source_range(source) if source is not None else None,
            block=self._block,
        )
        self.nodes.append(node)
        return node.id

    def _text(self, expression: exp.Expression) -> str:
        # A set operation starts with its left operand; reusing that text keeps
        # long UNION chains from being written out once per branch.
        text = self._texts.get(id(expression.this), "")
        if (
            not isinstance(expression, exp.SetOperation)
            or expression.args.get("with_") is not None
            or len(text) < DETAIL_LENGTH
        ):
            text = expression.sql(dialect=self.dialect, comments=False)[:DETAIL_LENGTH]
        if isinstance(expression, exp.SetOperation):
            self._texts[id(expression)] = text
        return text

    def _summary(self, operation: str, step: exp.Expression) -> str:
        """The part of the query a step is about, not the whole query."""
        if isinstance(step, exp.SetOperation):
            keyword = type(step).__name__.upper()
            return keyword if step.args.get("distinct") else f"{keyword} ALL"
        if operation == "Aggregate":
            query = step if isinstance(step, exp.Select) else step.parent
            windows = {
                id(node)
                for window in query.find_all(exp.Window)
                for node in window.walk()
            }
            functions = [
                node.sql(dialect=self.dialect, comments=False)
                for node in query.walk(
                    prune=lambda n: n is not query and isinstance(n, exp.Query)
                )
                if isinstance(node, exp.AggFunc) and id(node) not in windows
            ]
            parts = (
                [step.sql(dialect=self.dialect, comments=False).strip()]
                if step is not query
                else []
            )
            parts += [", ".join(dict.fromkeys(functions))] if functions else []
            return " · ".join(parts)[:DETAIL_LENGTH]
        if operation == "Project" and isinstance(step, exp.Select):
            items = (
                item.sql(dialect=self.dialect, comments=False)
                for item in step.expressions
            )
            return ", ".join(items)[:DETAIL_LENGTH]
        return self._text(step).strip()

    def _subqueries(self, scopes: list[Scope]) -> list[str]:
        return [
            self._add("Subquery", self._text(scope.expression), [self.roots[id(scope)]])
            for scope in scopes
        ]

    def _write(self, cte: exp.CTE) -> str:
        if id(cte) not in self._writes:
            queries = (exp.Select, exp.SetOperation, exp.DML)
            inputs = [
                self.roots[id(scope)]
                for scope in self._scopes
                if scope.expression.find_ancestor(*queries) is cte.this
            ]
            self._writes[id(cte)] = self._add(
                type(cte.this).__name__,
                self._text(cte.this),
                list(dict.fromkeys(inputs)),
            )
        return self._writes[id(cte)]

    def _source(self, source: _Source, subqueries: list[Scope]) -> str:
        origin = source.origin
        named = source.label
        if isinstance(source.relation, exp.Table):
            named = _table_sql(source.relation, self.dialect)
        if isinstance(origin, exp.Table):
            return self._add(
                "Scan",
                _table_sql(origin, self.dialect),
                self._subqueries(subqueries),
                origin,
            )
        if isinstance(origin, exp.CTE):
            return self._add("CTE", named, [self._write(origin)], source.relation)
        return self._add(
            "CTE" if origin is not None and origin.is_cte else "Subquery",
            named,
            [self.roots[id(origin)]] if id(origin) in self.roots else [],
            source.relation,
        )

    def add_scope(
        self,
        block: str,
        scope: Scope,
        sources: list[_Source],
        joins: list[JoinRange],
    ) -> None:
        self._block = block
        query = scope.expression
        operations = _query_operations(query)
        nested = {}
        for child in scope.subquery_scopes:
            consumer = _consumer(child.expression, query, operations)
            nested.setdefault(consumer, []).append(child)
        if isinstance(query, exp.SetOperation):
            inputs = [self.roots[id(child)] for child in scope.union_scopes]
        elif isinstance(query, exp.Subquery):
            inputs = [self.roots[id(child)] for child in scope.table_scopes]
        else:
            current = [
                self._source(source, nested.get(id(source.relation), []))
                for source in sources
            ]
            for join, start, middle, end in joins:
                inputs = [
                    current[start],
                    current[middle],
                    *self._subqueries(nested.get(id(join), [])),
                ]
                node = self._add("Join", self._text(join), inputs, join)
                current[start:end] = [node] * (end - start)
            inputs = list(dict.fromkeys(current))
        for position, (operation, step) in enumerate(operations):
            inputs = [*inputs, *self._subqueries(nested.get(position, []))]
            inputs = [
                self._add(operation, self._summary(operation, step), inputs, step)
            ]
        if not inputs:
            raise AnalysisError("SQL_UNSUPPORTED: query has no supported source")
        self.roots[id(scope)] = inputs[-1]
        self._scopes.append(scope)


def analyze(sql: str, filename: str = "<sql>", dialect: str = "postgres") -> Report:
    ast = parse_sql(sql, dialect)
    written_names = fold_names(ast, dialect)
    writes_data = any(isinstance(cte.this, exp.DML) for cte in ast.find_all(exp.CTE))
    try:
        scopes = list(traverse_scope(ast))
        layouts = {id(scope): _from_items(scope.expression) for scope in scopes}
        visible = {
            id(scope): _visible_sources(scope, layouts[id(scope)][0], writes_data)
            for scope in scopes
        }
    except (ValueError, KeyError, OptimizeError) as exc:
        raise AnalysisError(f"SQL_SCOPE_ERROR: {exc}") from exc
    if not scopes:
        raise AnalysisError("SQL_UNSUPPORTED: query has no supported SELECT scope")
    columns = {}
    shared = {}
    seen_columns = set()
    for scope in scopes:
        joins = layouts[id(scope)][1]
        shared[id(scope)] = _shared_columns(visible[id(scope)], joins)
        columns[id(scope)] = []
        for column in scope.columns:
            if id(column) in seen_columns:
                continue
            seen_columns.add(id(column))
            status, candidates = _column_candidates(column, scope, visible)
            if status == "AMBIGUOUS" and not column.table and len(joins) > 1:
                candidates = _joined_sources(column, candidates, joins)
            columns[id(scope)].append(
                (
                    column,
                    status,
                    candidates,
                    _names_select_item(column, scope.expression),
                )
            )
    # Names are matched; from here on they are only shown.
    for identifier, name in written_names:
        identifier.set("this", name)
    scope_ids = {id(scope): f"scope-{number}" for number, scope in enumerate(scopes)}
    references = []
    query_scopes = []
    reference_ids = {}
    lookups = {}
    flow = _FlowBuilder(dialect)
    for scope in scopes:
        scope_id = scope_ids[id(scope)]
        for source in visible[id(scope)]:
            table = source.relation
            if not isinstance(table, exp.Table):
                continue
            relation = _relation_name(source, dialect)
            references.append(
                Reference(
                    f"ref-{len(references)}",
                    "TABLE",
                    table.name,
                    table.db,
                    table.alias,
                    scope_id,
                    "RESOLVED",
                    source_range(table),
                    [_table_sql(table, dialect) if relation else source.label],
                    relation=relation,
                )
            )
        for column, status, candidates, select_item in columns[id(scope)]:
            reference_ids[id(column)] = (f"ref-{len(references)}", scope_id)
            references.append(
                Reference(
                    f"ref-{len(references)}",
                    "COLUMN",
                    column.name,
                    column.table,
                    "",
                    scope_id,
                    status,
                    source_range(column),
                    sorted(source.label for source in candidates),
                    select_item=select_item,
                )
            )
        sources, outer = _lookup(scope, visible)
        lookups[scope_id] = sources
        query_scopes.append(
            QueryScope(
                scope_id,
                scope_ids.get(id(outer)),
                {source.label: _relation_name(source, dialect) for source in sources},
                [
                    SharedColumns(
                        names,
                        [source.label for source in left],
                        [source.label for source in right],
                    )
                    for names, left, right in shared.get(
                        id(scope.parent if scope.is_udtf else scope), []
                    )
                ],
            )
        )
        flow.add_scope(scope_id, scope, visible[id(scope)], layouts[id(scope)][1])
    warnings = [
        "PARSED does not establish database executability or object existence.",
        "SQL Flow describes SQL structure, not the DBMS execution order.",
        "Source mapping covers parser-provided token ranges only.",
    ]
    if writes_data:
        warnings.append(
            "The query contains a data-modifying CTE. Running it changes data; its own target table and columns are not listed as references."
        )
    return Report(
        filename,
        sql,
        dialect,
        "PARSED",
        ast_model(ast, dialect),
        references,
        SqlFlow(flow.nodes, flow.roots[id(scopes[-1])]),
        warnings,
        scopes=query_scopes,
        table_map=build_table_map(
            scopes, visible, layouts, lookups, reference_ids, dialect
        ),
    )
