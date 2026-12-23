"""Keep SQLGlot details on the analysis side of the report boundary."""

from itertools import count

import sqlglot
from sqlglot import exp
from sqlglot.dialects.dialect import Dialect, NormalizationStrategy
from sqlglot.errors import ErrorLevel, ParseError, TokenError
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers

from sqlpvi.models import AstNode, SourceRange


class AnalysisError(ValueError):
    """An input cannot be represented by the supported analysis contract."""


def parse_sql(sql: str, dialect: str) -> exp.Query:
    try:
        statements = [
            node
            for node in sqlglot.parse(sql, read=dialect, error_level=ErrorLevel.RAISE)
            if node is not None
        ]
    except (ParseError, TokenError, ValueError) as exc:
        raise AnalysisError(f"SQL_PARSE_ERROR: {exc}") from exc
    if len(statements) != 1:
        raise AnalysisError("SQL_INPUT_ERROR: provide exactly one SQL statement")
    if not isinstance(statements[0], exp.Query):
        raise AnalysisError("SQL_UNSUPPORTED: only query statements are supported")
    return statements[0]


def fold_names(ast: exp.Query, dialect: str) -> list[tuple[exp.Identifier, str]]:
    """Normalize names for matching; return those the DBMS itself never rewrites."""
    strategy = Dialect.get_or_raise(dialect).normalization_strategy
    written = []
    if strategy is NormalizationStrategy.CASE_INSENSITIVE:
        written = [(node, node.name) for node in ast.find_all(exp.Identifier)]
    normalize_identifiers(ast, dialect=dialect)
    return written


def source_range(node: exp.Expression) -> SourceRange | None:
    leaf = node if node.meta else node.this
    if not isinstance(leaf, exp.Expression):
        return None
    meta = leaf.meta
    if not all(key in meta for key in ("start", "end", "line", "col")):
        return None
    # The parser reports the column where the token ends. A token that spans lines
    # has no start column here, so it keeps the reported position.
    column = meta["col"] - (meta["end"] - meta["start"])
    return SourceRange(
        meta["start"],
        meta["end"] + 1,
        meta["line"],
        column if column > 0 else meta["col"],
    )


def _options(node: exp.Expression) -> dict[str, object]:
    return {
        key: value
        for key, value in node.args.items()
        if value and not isinstance(value, (exp.Expression, list))
    }


def _operands(node: exp.Expression) -> list[exp.Expression]:
    """a AND b AND c is one node with three operands, however long the chain is."""
    children = list(node.iter_expressions())
    if not isinstance(
        node, (exp.Connector, exp.SetOperation, exp.DPipe, exp.Add, exp.Mul)
    ):
        return children
    options = _options(node)
    rest = [child for child in children if child is not node.this]
    operands = []
    left = node.this
    while (
        type(left) is type(node)
        and _options(left) == options
        and len(list(left.iter_expressions())) == 2
    ):
        operands.append(left.expression)
        left = left.this
    return [left, *reversed(operands), *rest]


def ast_model(node: exp.Expression, dialect: str, counter=None) -> AstNode:
    if counter is None:
        counter = count()
    return AstNode(
        id=f"ast-{next(counter)}",
        kind=type(node).__name__,
        label=node.sql(dialect=dialect, comments=False)[:160],
        source=source_range(node),
        children=[ast_model(child, dialect, counter) for child in _operands(node)],
    )
