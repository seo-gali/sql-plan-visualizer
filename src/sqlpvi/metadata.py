"""Catalog evidence can strengthen bindings; incomplete evidence cannot."""

from sqlpvi.db.safety import DatabaseError
from sqlpvi.models import (
    ColumnMetadata,
    QueryScope,
    Reference,
    RelationMetadata,
    Report,
    SharedColumns,
)

# Every PostgreSQL table has these, and pg_attribute lists them separately.
SYSTEM_COLUMNS = {"ctid", "xmin", "xmax", "cmin", "cmax", "tableoid"}


def enrich_postgres(report: Report, connection) -> None:
    try:
        import psycopg
    except ImportError:
        raise DatabaseError(
            "DATABASE_CONFIG_ERROR: install sql-plan-visualizer[postgres] for PostgreSQL"
        ) from None
    report.metadata = []
    report.warnings = [
        warning
        for warning in report.warnings
        if not warning.startswith("Metadata unavailable for ")
        and warning != "Catalog statistics are estimates and may be stale."
    ]
    relations = {ref.relation for ref in report.references if ref.relation}
    known = {}
    for relation in sorted(relations):
        try:
            with connection.transaction():
                table = connection.execute(
                    "SELECT c.oid, n.nspname, c.relname, c.reltuples "
                    "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE c.oid=to_regclass(%s) AND has_table_privilege(c.oid, 'SELECT')",
                    (relation,),
                ).fetchone()
                if table is None:
                    report.warnings.append(f"Metadata unavailable for {relation}.")
                    continue
                oid, schema, name, rows = table
                columns = connection.execute(
                    "SELECT a.attname, format_type(a.atttypid,a.atttypmod), "
                    "NOT a.attnotnull, s.null_frac, s.n_distinct "
                    "FROM pg_attribute a LEFT JOIN pg_stats s ON "
                    "s.schemaname=%s AND s.tablename=%s AND s.attname=a.attname "
                    "WHERE a.attrelid=%s AND a.attnum>0 AND NOT a.attisdropped "
                    "ORDER BY a.attnum",
                    (schema, name, oid),
                ).fetchall()
                indexes = connection.execute(
                    "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname=%s AND tablename=%s",
                    (schema, name),
                ).fetchall()
                evidence = RelationMetadata(
                    relation,
                    schema,
                    name,
                    None if rows < 0 else rows,
                    [ColumnMetadata(*column) for column in columns],
                    dict(indexes),
                )
                report.metadata.append(evidence)
                known[relation] = SYSTEM_COLUMNS | {
                    column.name for column in evidence.columns
                }
        except psycopg.Error:
            report.warnings.append(f"Metadata unavailable for {relation}.")
    bind_catalog(report, known)
    report.warnings.append("Catalog statistics are estimates and may be stale.")


def _is_one_column(matches: list[str], shared: list[SharedColumns], name: str) -> bool:
    """Whether joins with USING or NATURAL merge every match into one column."""
    groups = [{label} for label in matches]
    for join in shared:
        if join.names is not None and name not in join.names:
            continue
        left = [group for group in groups if group & set(join.left)]
        right = [group for group in groups if group & set(join.right)]
        if len(left) == len(right) == 1:
            groups.remove(right[0])
            left[0].update(right[0])
    return len(groups) == 1


def _catalog_verdict(
    reference: Reference, scopes: dict[str, QueryScope], known: dict[str, set[str]]
) -> tuple[str, list[str]] | None:
    """Follow SQL name lookup outwards; None means the evidence is incomplete."""
    if reference.qualifier and not reference.candidates:
        return None
    name = reference.name
    checked = False
    whole_row = False
    scope = scopes.get(reference.scope)
    while scope is not None:
        relations = scope.relations
        if reference.qualifier or scope.id == reference.scope:
            relations = {
                label: relation
                for label, relation in relations.items()
                if label in reference.candidates
            }
        if any(relation not in known for relation in relations.values()):
            return None
        checked = checked or bool(relations)
        matches = sorted(
            label for label, relation in relations.items() if name in known[relation]
        )
        if matches:
            one = _is_one_column(matches, scope.shared, name)
            return "RESOLVED" if one else "AMBIGUOUS", matches
        if reference.qualifier:
            if relations:
                break
        else:
            whole_row = whole_row or name in relations
            if reference.select_item and scope.id == reference.scope:
                return "RESOLVED", ["SELECT list"]
        scope = scopes.get(scope.outer)
    if whole_row:
        return "RESOLVED", [name]
    return ("UNRESOLVED", []) if checked else None


def bind_catalog(report: Report, known: dict[str, set[str]]) -> None:
    original = {reference.id: reference for reference in report.static_references}
    scopes = {scope.id: scope for scope in report.scopes}
    for reference in report.references:
        static = original[reference.id]
        reference.candidates = list(static.candidates)
        reference.status = static.status
        reference.basis = static.basis
        if reference.kind == "TABLE":
            if reference.relation in known:
                reference.basis = "DATABASE"
            continue
        verdict = _catalog_verdict(reference, scopes, known)
        if verdict is not None:
            reference.status, reference.candidates = verdict
            reference.basis = "DATABASE"
