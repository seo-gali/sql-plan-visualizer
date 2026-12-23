"""Parser-independent analysis and report contracts."""

from copy import deepcopy
from dataclasses import dataclass, field


@dataclass
class SourceRange:
    start: int
    end: int
    line: int
    column: int


@dataclass
class AstNode:
    id: str
    kind: str
    label: str
    source: SourceRange | None
    children: list["AstNode"] = field(default_factory=list)


@dataclass
class Reference:
    id: str
    kind: str
    name: str
    qualifier: str
    alias: str
    scope: str
    status: str
    source: SourceRange | None
    candidates: list[str] = field(default_factory=list)
    basis: str = "STATIC"
    relation: str | None = None
    # A GROUP BY name that a SELECT item also has.
    select_item: bool = False


@dataclass
class SharedColumns:
    """Columns a USING or NATURAL join (names is None) exposes once."""

    names: list[str] | None
    left: list[str]
    right: list[str]


@dataclass
class QueryScope:
    """What an unqualified name can bind to; `outer` is searched next."""

    id: str
    outer: str | None
    relations: dict[str, str | None]
    shared: list[SharedColumns] = field(default_factory=list)


@dataclass
class MapBlock:
    """One query block; `part` numbers blocks of one name, such as UNION operands."""

    id: str
    kind: str
    name: str
    clause: str
    part: str = ""
    # The first block of the same name; equal to `id` unless part of a UNION.
    group: str = ""


@dataclass
class MapTable:
    """One FROM item; `reads` is the block that produces its rows."""

    id: str
    block: str
    kind: str
    name: str
    alias: str
    all_columns: bool
    reads: str | None
    source: SourceRange | None


@dataclass
class MapJoin:
    id: str
    block: str
    kind: str
    left: list[str]
    right: list[str]
    using: list[str]
    source: SourceRange | None


@dataclass
class MapCondition:
    """One AND operand; `queries` are the blocks of the subqueries inside it."""

    block: str
    clause: str
    text: str
    references: list[str]
    join: str | None
    queries: list[str] = field(default_factory=list)


@dataclass
class TableMap:
    """How the tables of a query relate; `lookups` maps names to tables by scope."""

    blocks: list[MapBlock] = field(default_factory=list)
    tables: list[MapTable] = field(default_factory=list)
    joins: list[MapJoin] = field(default_factory=list)
    conditions: list[MapCondition] = field(default_factory=list)
    lookups: dict[str, dict[str, str]] = field(default_factory=dict)


@dataclass
class SqlFlowNode:
    id: str
    operation: str
    detail: str
    inputs: list[str]
    source: SourceRange | None = None
    basis: str = "STATIC"
    # The query block (scope) this step belongs to.
    block: str = ""


@dataclass
class SqlFlow:
    nodes: list[SqlFlowNode]
    root: str


@dataclass
class PlanNode:
    id: str
    operation: str
    relation: str | None
    access_method: str | None
    estimated_rows: float | None
    estimated_cost: float | None
    children: list["PlanNode"]
    details: dict
    actual_rows: float | None = None
    actual_loops: float | None = None
    actual_time_ms: float | None = None
    buffers: dict = field(default_factory=dict)


@dataclass
class ExecutionPlan:
    vendor: str
    mode: str
    root: PlanNode
    basis: str = "DATABASE"
    planning_time_ms: float | None = None
    execution_time_ms: float | None = None


@dataclass
class ColumnMetadata:
    name: str
    data_type: str
    nullable: bool
    null_fraction: float | None
    distinct_estimate: float | None


@dataclass
class RelationMetadata:
    relation: str
    schema: str
    name: str
    estimated_rows: float | None
    columns: list[ColumnMetadata]
    indexes: dict[str, str]
    basis: str = "DATABASE"


@dataclass
class Evidence:
    id: str
    target_id: str
    observation: str
    basis: str = "DATABASE"


@dataclass
class Recommendation:
    id: str
    title: str
    evidence: list[Evidence]
    reason: str
    conditions: str
    limitations: str
    verification: str
    suggested_sql: str
    basis: str = "RECOMMENDATION"


@dataclass
class Report:
    filename: str
    sql: str
    dialect: str
    status: str
    ast: AstNode
    references: list[Reference]
    flow: SqlFlow
    warnings: list[str] = field(default_factory=list)
    basis: str = "STATIC"
    plan: ExecutionPlan | None = None
    metadata: list[RelationMetadata] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)
    scopes: list[QueryScope] = field(default_factory=list)
    table_map: TableMap | None = None
    static_references: list[Reference] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.static_references = deepcopy(self.references)
