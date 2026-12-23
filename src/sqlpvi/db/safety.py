"""Shared statement boundary; each vendor adds its transaction protections."""

from ipaddress import ip_address

from sqlglot import exp

from sqlpvi.parser import parse_sql

# Built-ins without side effects, each planned on the fixture DBMS it is listed for.
# These are SQLGlot's names: where a DBMS has no such built-in, the same name would
# call a user's function, so a name is listed only for the dialects that passed.
# fmt: off
COMMON_FUNCTIONS = {
    "COUNT", "SUM", "AVG", "MIN", "MAX", "COALESCE", "NULLIF", "LOWER", "UPPER", "ABS",
    "ROUND", "CAST", "TRY_CAST", "CASE", "IF", "EXISTS", "AND", "OR", "ROW_NUMBER",
    "RANK", "DENSE_RANK", "PERCENT_RANK", "CUME_DIST", "NTILE", "LAG", "LEAD",
    "FIRST_VALUE", "LAST_VALUE", "STDDEV", "GROUP_CONCAT", "CONCAT", "CONCAT_WS",
    "LENGTH", "SUBSTRING", "LEFT", "RIGHT", "TRIM", "REPLACE", "REVERSE",
    "STR_POSITION", "CEIL", "FLOOR", "POWER", "SQRT", "SIGN", "EXP", "LN",
    "CURRENT_TIMESTAMP", "EXTRACT", "TIME_TO_STR",
}
DIALECT_FUNCTIONS = {
    "postgres": {
        "CURRENT_DATE", "LOCALTIME", "LOCALTIMESTAMP", "TIMESTAMP_TRUNC", "STR_TO_DATE",
        "STR_TO_TIME", "UNIX_TO_TIME", "MAKE_INTERVAL", "JUSTIFY_DAYS", "ASCII", "CHR",
        "BIT_LENGTH", "INITCAP", "MD5", "SPLIT_PART", "STARTS_WITH", "TRANSLATE",
        "REGEXP_LIKE", "REGEXP_I_LIKE", "REGEXP_REPLACE", "GREATEST", "LEAST", "LOG",
        "TRUNC", "WIDTH_BUCKET", "NTH_VALUE", "STDDEV_POP", "STDDEV_SAMP", "VARIANCE",
        "VARIANCE_POP", "CORR", "COVAR_POP", "COVAR_SAMP", "PERCENTILE_CONT",
        "PERCENTILE_DISC", "MODE", "LOGICAL_AND", "LOGICAL_OR", "GROUPING", "ARRAY",
        "ARRAY_AGG", "ARRAY_SIZE", "ARRAY_POSITION", "ARRAY_TO_STRING",
        "STRING_TO_ARRAY", "ARRAY_CONTAINS_ALL", "UNNEST", "EXPLODE", "JSON_EXTRACT",
        "JSON_EXTRACT_SCALAR", "JSONB_EXTRACT", "JSONB_EXTRACT_SCALAR",
        "J_S_O_N_ARRAY_AGG", "J_S_O_N_B_OBJECT_AGG",
    },
    "mysql": {
        "CURRENT_DATE", "CURRENT_TIME", "UTC_TIMESTAMP", "DATE_ADD", "DATE_SUB",
        "DATEDIFF", "TIMESTAMPDIFF", "STR_TO_DATE", "LAST_DAY", "YEAR", "QUARTER",
        "MONTH", "WEEK", "DAY", "DAY_OF_WEEK", "DAY_OF_MONTH", "DAY_OF_YEAR", "HOUR",
        "MINUTE", "SECOND", "TIME", "UNIX_TO_TIME", "TS_OR_DS_TO_DATE",
        "TS_OR_DS_TO_TIMESTAMP", "SUBSTRING_INDEX", "MD5", "NUMBER_TO_STR", "GREATEST",
        "LEAST", "TRUNC", "NTH_VALUE", "STDDEV_POP", "STDDEV_SAMP", "VARIANCE",
        "BITWISE_OR_AGG", "XOR", "JSON_EXTRACT",
    },
    "tsql": {
        "DATE_ADD", "DATEDIFF", "DATE_FROM_PARTS", "LAST_DAY", "YEAR", "MONTH", "DAY",
        "TIME_STR_TO_TIME", "TS_OR_DS_TO_DATE", "CONVERT", "NUMBER_TO_STR", "STUFF",
        "ASCII", "GROUPING", "JSON_EXTRACT_SCALAR",
    },
}
# Built-ins SQLGlot passes through under the name the query used.
UNTRANSLATED_FUNCTIONS = {
    "postgres": {
        "AGE", "CARDINALITY", "EVERY", "ISFINITE", "JSONB_AGG", "JSONB_ARRAY_LENGTH",
        "JSONB_BUILD_OBJECT", "JSONB_EXTRACT_PATH_TEXT", "JSONB_TYPEOF",
        "JSON_BUILD_OBJECT", "MAKE_DATE", "OCTET_LENGTH", "TO_JSONB",
    },
    "mysql": {
        "FIELD", "FIND_IN_SET", "JSON_UNQUOTE", "NOW", "UNIX_TIMESTAMP", "WEEKDAY",
    },
    "tsql": {
        "CHOOSE", "DATALENGTH", "GETUTCDATE", "ISNUMERIC", "PATINDEX", "STDEVP",
        "SYSUTCDATETIME", "VAR", "VARP",
    },
}
# fmt: on


class DatabaseError(ValueError):
    """A safe user-facing database error, never a driver exception string."""


def is_loopback_host(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def _is_allowed_function(
    node: exp.Func, allowed_functions: set[str], allowed_names: set[str]
) -> bool:
    if isinstance(node.parent, exp.Dot):
        return False
    if isinstance(node, exp.Anonymous):
        # A quoted name is matched by case in the DBMS, so it can be another function.
        quoted = isinstance(node.this, exp.Identifier) and node.this.args.get("quoted")
        return not quoted and node.name.upper() in allowed_names
    return node.sql_name() in allowed_functions


def _function_name(node: exp.Func, dialect: str) -> str:
    if isinstance(node, exp.Anonymous):
        return node.name
    called = node.sql(dialect=dialect, comments=False).partition("(")[0]
    return called if called.replace("_", "").isalnum() else node.sql_name()


def safe_query(sql: str, dialect: str = "postgres") -> str:
    ast = parse_sql(sql, dialect)
    prohibited = (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock)
    allowed_table_hints = {"NOLOCK", "READUNCOMMITTED", "FORCESEEK", "FORCESCAN"}
    allowed_functions = COMMON_FUNCTIONS | DIALECT_FUNCTIONS.get(dialect, set())
    allowed_names = UNTRANSLATED_FUNCTIONS.get(dialect, set())
    for node in ast.walk():
        if isinstance(node, prohibited):
            raise DatabaseError(
                "DATABASE_UNSAFE_SQL: writes and locking are prohibited"
            )
        if isinstance(node, exp.WithTableHint) and (
            dialect != "tsql"
            or not node.expressions
            or any(
                not isinstance(hint, exp.Var)
                or hint.name.upper() not in allowed_table_hints
                for hint in node.expressions
            )
        ):
            raise DatabaseError(
                "DATABASE_UNSAFE_SQL: table hint is outside the allowlist"
            )
        if isinstance(node, exp.Func) and not _is_allowed_function(
            node, allowed_functions, allowed_names
        ):
            raise DatabaseError(
                "DATABASE_UNSAFE_SQL: function is outside the allowlist: "
                + _function_name(node, dialect)
            )
        if isinstance(node, exp.Operator):
            schema, _, _ = str(node.args.get("operator")).rpartition(".")
            if schema.lower() not in ("", "pg_catalog"):
                raise DatabaseError(
                    "DATABASE_UNSAFE_SQL: operators outside pg_catalog are prohibited"
                )
        if (
            isinstance(node, exp.DataType)
            and node.this == exp.DataType.Type.USERDEFINED
        ):
            raise DatabaseError("DATABASE_UNSAFE_SQL: custom type casts are prohibited")
    return ast.sql(dialect=dialect, comments=False)
