"""Lay out the table diagram: joined tables sit in neighbouring columns."""

from dataclasses import dataclass, field
from unicodedata import east_asian_width

from sqlpvi.models import (
    MapBlock,
    MapCondition,
    MapTable,
    Reference,
    Report,
    SourceRange,
)

CHAR = 7.3
ROW = 22
HEAD = 50
MARGIN = 16
CARD_GAP = 26
LABEL_GAP = 8
LINE = 16
SHOWN = 3
LANE = 9
TEXT_LIMIT = 38


def _width(text: str) -> float:
    return CHAR * sum(2 if east_asian_width(char) in "WF" else 1 for char in text)


def _short(text: str, limit: int = TEXT_LIMIT) -> str:
    text = " ".join(text.split())
    if _width(text) <= limit * CHAR:
        return text
    text = text[:limit]
    while _width(text) > (limit - 1) * CHAR:
        text = text[:-1]
    return text + "…"


@dataclass
class Row:
    name: str
    joined: bool = False
    unconfirmed: bool = False
    source: SourceRange | None = None
    y: float = 0


@dataclass
class Card:
    id: str
    table: MapTable
    outer: bool
    rows: dict[str, Row] = field(default_factory=dict)
    filters: list[MapCondition] = field(default_factory=list)
    sources: list[SourceRange] = field(default_factory=list)
    # A join to several tables at once has no single table to draw a line to.
    join: str = ""
    layer: int = 0
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0

    @property
    def kind(self) -> str:
        return "OUTER" if self.outer else self.table.kind

    @property
    def title(self) -> str:
        return _short(self.table.name, 30)

    @property
    def shown_filters(self) -> list[tuple[str, str, float]]:
        top = self.y + HEAD + ROW * len(self.rows) + 8
        return [
            (item.clause, _short(item.text), top + 34 * at + 14)
            for at, item in enumerate(self.filters)
        ]

    def measure(self) -> None:
        texts = [_width(self.title) + _width(self.table.alias) + 30, 150]
        texts += [_width(row.name) + 40 for row in self.rows.values()]
        texts += [_width(_short(item.text)) + 6 for item in self.filters]
        if self.join:
            texts.append(_width(self.join) + 120)
        self.w = max(texts) + 24
        self.h = HEAD + ROW * len(self.rows) + 8
        if self.filters:
            self.h += 34 * len(self.filters) + 4


@dataclass
class Edge:
    left: Card
    right: Card
    kind: str
    conditions: list[MapCondition] = field(default_factory=list)
    rows: tuple[str, str] | None = None
    path: str = ""
    x: float = 0
    y: float = 0
    w: float = 0

    @property
    def lines(self) -> list[str]:
        shown = [_short(item.text, 34) for item in self.conditions[:SHOWN]]
        more = len(self.conditions) - len(shown)
        return [*shown, f"(+{more})"] if more else shown

    @property
    def height(self) -> float:
        return 24 + LINE * len(self.lines)

    def anchor(self, card: Card) -> float:
        if self.rows:
            row = card.rows.get(self.rows[0 if card is self.left else 1])
            if row is not None:
                return card.y + row.y
        return card.y + HEAD / 2


@dataclass
class Diagram:
    block: MapBlock
    cards: list[Card]
    edges: list[Edge]
    others: list[MapCondition]
    unplaced: list[str]
    width: float = 0
    height: float = 0

    @property
    def wide(self) -> bool:
        return self.block.kind == "MAIN" or self.width > 560

    @property
    def scale(self) -> float:
        return max(1, min(1.25, (1150 if self.wide else 560) / self.width))


class _Block:
    def __init__(self, report: Report, block: MapBlock, tables: dict) -> None:
        self.report = report
        self.block = block
        self.tables = tables
        self.cards: dict[str, Card] = {}
        self.edges: dict[frozenset, Edge] = {}
        self.others: list[MapCondition] = []
        self.unplaced: dict[str, None] = {}
        self.owners: dict[str, tuple[Card, str]] = {}
        for table in tables.values():
            if table.block == block.id:
                card = Card(f"{block.id}-{table.id}", table, False)
                if table.all_columns:
                    card.rows["*"] = Row("*")
                if table.source:
                    card.sources.append(table.source)
                self.cards[table.id] = card

    def _key(self, name: str) -> str:
        return name if self.report.dialect == "postgres" else name.casefold()

    def place(self, reference: Reference, table: MapTable | None) -> None:
        written = ".".join(filter(None, (reference.qualifier, reference.name)))
        if table is None:
            if not reference.select_item:
                self.unplaced[written] = None
            return
        if reference.select_item and reference.status != "RESOLVED":
            return
        card = self.cards.setdefault(
            table.id, Card(f"{self.block.id}-{table.id}", table, True)
        )
        key = self._key(reference.name)
        row = card.rows.setdefault(key, Row(reference.name, source=reference.source))
        row.unconfirmed = row.unconfirmed or reference.status != "RESOLVED"
        if reference.source:
            card.sources.append(reference.source)
        self.owners[reference.id] = (card, key)

    def _connect(self, left: Card, right: Card, kind: str) -> Edge:
        pair = frozenset((left.id, right.id))
        if pair not in self.edges:
            self.edges[pair] = Edge(left, right, kind)
        return self.edges[pair]

    def _apply(self, condition, kind: str, right_ids: set[str]) -> bool:
        """Draw one condition; False when its tables are not all known."""
        known = [self.owners[ref] for ref in condition.references if ref in self.owners]
        cards = list({card.id: card for card, _ in known}.values())
        if len(known) < len(condition.references) or not cards:
            return False
        if len(cards) == 1:
            cards[0].filters.append(condition)
            return True
        rights = [card for card in cards if card.table.id in right_ids]
        if len(cards) > 2 and not rights:
            return False
        right = rights[0] if rights else cards[1]
        for left in cards:
            if left is right or (left in rights and len(rights) < len(cards)):
                continue
            edge = self._connect(left, right, kind if rights else condition.clause)
            edge.conditions.append(condition)
            columns = {card.id: key for card, key in reversed(known)}
            for card in (left, right):
                card.rows[columns[card.id]].joined = True
            if edge.rows is None:
                edge.rows = (columns[edge.left.id], columns[edge.right.id])
        return True

    def _linked(self, left_ids: list[str], right_ids: list[str]) -> bool:
        ends = [{e.left.table.id, e.right.table.id} for e in self.edges.values()]
        reached = set(right_ids)
        grown = True
        while grown:
            grown = False
            for end in ends:
                if end & reached and not end <= reached:
                    reached |= end
                    grown = True
        return bool(reached & set(left_ids))

    def connect(self) -> None:
        table_map = self.report.table_map
        conditions = [c for c in table_map.conditions if c.block == self.block.id]
        joins = [join for join in table_map.joins if join.block == self.block.id]
        for join in joins:
            mine = [c for c in conditions if c.join == join.id]
            left, right = self.cards[join.left[0]], self.cards[join.right[0]]
            unknown = [
                c for c in mine if not self._apply(c, join.kind, set(join.right))
            ]
            if join.kind == ",":
                continue
            linked = any(
                {edge.left.table.id, edge.right.table.id} & set(join.right)
                and {edge.left.table.id, edge.right.table.id} & set(join.left)
                for edge in self.edges.values()
            )
            if not linked:
                using = []
                if join.using:
                    names = ", ".join(join.using)
                    text = f"USING ({names})"
                    using = [MapCondition(join.block, "", text, [], join.id)]
                certain = len(join.left) == 1 and len(join.right) == 1
                for card in (left, right) if certain else (right,):
                    for name in join.using:
                        row = card.rows.setdefault(self._key(name), Row(name))
                        row.joined = True
                if not certain:
                    right.join = join.kind
                    self.others += using + unknown
                    continue
                edge = self._connect(left, right, join.kind)
                edge.conditions += using + unknown
                if join.using:
                    key = self._key(join.using[0])
                    edge.rows = (key, key)
            else:
                self.others += unknown
        for condition in conditions:
            if condition.join is None and (
                condition.clause == "HAVING"
                or not self._apply(condition, "WHERE", set())
            ):
                self.others.append(condition)
        for join in joins:
            if join.kind == "," and not self._linked(join.left, join.right):
                right = self.cards[join.right[0]]
                if len(join.left) == 1:
                    self._connect(self.cards[join.left[0]], right, "CROSS JOIN")
                else:
                    right.join = "CROSS JOIN"

    def _layers(self) -> list[list[Card]]:
        near: dict[str, list[Card]] = {}
        for edge in self.edges.values():
            near.setdefault(edge.left.id, []).append(edge.right)
            near.setdefault(edge.right.id, []).append(edge.left)
        layers: list[list[Card]] = []
        seen = set()
        for start in self.cards.values():
            if start.id in seen:
                continue
            seen.add(start.id)
            # Breadth first, so an edge never skips a column.
            level, depth = [start], 0
            while level:
                if depth == len(layers):
                    layers.append([])
                layers[depth] += level
                following = []
                for card in level:
                    card.layer = depth
                    for other in near.get(card.id, []):
                        if other.id not in seen:
                            seen.add(other.id)
                            following.append(other)
                level, depth = following, depth + 1
        return layers

    def layout(self) -> Diagram:
        layers = self._layers()
        for card in self.cards.values():
            card.measure()
            for at, row in enumerate(card.rows.values()):
                row.y = HEAD + ROW * at + ROW / 2 + 2
        for layer in layers:
            y = MARGIN
            for card in layer:
                card.y = y
                y += card.h + CARD_GAP
        bottom = max(card.y + card.h for card in self.cards.values())
        x = MARGIN
        for depth, layer in enumerate(layers):
            width = max(card.w for card in layer)
            for card in layer:
                card.x, card.w = x, width
            x += width
            edges = [
                edge
                for edge in self.edges.values()
                if min(edge.left.layer, edge.right.layer) == depth
            ]
            if edges:
                x, low = self._route(edges, x)
                bottom = max(bottom, low)
        return Diagram(
            self.block,
            list(self.cards.values()),
            list(self.edges.values()),
            self.others,
            list(self.unplaced),
            x + MARGIN,
            bottom + MARGIN,
        )

    @staticmethod
    def _route(edges: list[Edge], x: float) -> tuple[float, float]:
        """Give every edge its own label row and its own vertical lanes."""

        def ends(edge: Edge) -> tuple[Card, Card]:
            if edge.left.layer <= edge.right.layer:
                return edge.left, edge.right
            return edge.right, edge.left

        def aim(edge: Edge) -> float:
            near, far = ends(edge)
            if near.layer == far.layer:
                return (edge.anchor(near) + edge.anchor(far)) / 2
            return edge.anchor(far)

        edges = sorted(edges, key=aim)
        last = MARGIN
        for edge in edges:
            edge.y = max(aim(edge), last + edge.height / 2)
            last = edge.y + edge.height / 2 + LABEL_GAP
            edge.w = max(_width(text) for text in (edge.kind, *edge.lines)) + 20
        starts = []
        stops = []
        for edge in edges:
            near, far = ends(edge)
            starts.append((edge, edge.anchor(near)))
            if near.layer == far.layer:
                starts.append((edge, edge.anchor(far)))
            else:
                stops.append((edge, edge.anchor(far)))

        def lanes(points: list[tuple[Edge, float]]) -> dict[tuple[int, float], int]:
            up = sorted((p for p in points if p[0].y < p[1]), key=lambda p: p[0].y)
            down = sorted((p for p in points if p[0].y >= p[1]), key=lambda p: -p[0].y)
            return {(id(e), y): at for at, (e, y) in enumerate([*up, *down])}

        left, right = lanes(starts), lanes(stops)
        label_x = x + 22 + LANE * len(starts)
        width = max(edge.w for edge in edges)
        finish = label_x + width + (22 + LANE * len(stops) if stops else 0)
        for edge, y in starts:
            lane = x + 14 + LANE * left[id(edge), y]
            edge.path += f"M{x:g} {y:g}H{lane:g}V{edge.y:g}H{label_x:g}"
        for edge, y in stops:
            lane = finish - 14 - LANE * right[id(edge), y]
            edge.path += f"M{label_x + width:g} {edge.y:g}H{lane:g}V{y:g}H{finish:g}"
        for edge in edges:
            edge.x, edge.w = label_x, width
        return finish, max(edge.y + edge.height / 2 for edge in edges)


def build_diagrams(report: Report) -> list[Diagram]:
    table_map = report.table_map
    if table_map is None:
        return []
    tables = {table.id: table for table in table_map.tables}
    outer = {scope.id: scope.outer for scope in report.scopes}
    blocks = {block.id: _Block(report, block, tables) for block in table_map.blocks}
    for reference in report.references:
        if reference.kind != "COLUMN" or reference.scope not in blocks:
            continue
        table = None
        if len(reference.candidates) == 1:
            scope = reference.scope
            while scope is not None and table is None:
                found = table_map.lookups[scope].get(reference.candidates[0])
                table = tables.get(found)
                scope = outer.get(scope)
        blocks[reference.scope].place(reference, table)
    diagrams = []
    for block in blocks.values():
        block.connect()
        diagrams.append(block.layout())
    return diagrams
