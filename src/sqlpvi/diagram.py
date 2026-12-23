"""Lay out one diagram of the whole query: a small box for every table."""

from dataclasses import dataclass, field
from itertools import combinations, permutations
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
CARD = 42
CARD_GAP = 8
PAD = 12
HEAD = 34
PART = 20
ZONE_GAP = 30
LANE = 7
MARGIN = 14


def _width(text: str) -> float:
    """An upper bound for proportional text, which the server cannot measure."""
    return sum(
        12.5
        if east_asian_width(char) in "WF"
        else 9
        if char.isupper() or char in "mw%@&"
        else CHAR
        for char in text
    )


def _short(text: str, limit: int = 26) -> str:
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
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = CARD

    @property
    def title(self) -> str:
        return _short(self.table.name)

    @property
    def middle(self) -> float:
        return self.y + self.h / 2


@dataclass
class Edge:
    left: Card
    right: Card
    kind: str
    conditions: list[MapCondition] = field(default_factory=list)
    path: str = ""

    @property
    def keeps_unmatched(self) -> bool:
        return any(word in self.kind for word in ("LEFT", "RIGHT", "FULL", "OUTER"))


@dataclass
class Zone:
    """One named part of the query, with its UNION operands together."""

    id: str
    block: MapBlock
    parts: list["_Block"] = field(default_factory=list)
    # Where each UNION operand after the first begins.
    dividers: list[float] = field(default_factory=list)
    depth: int = 0
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0

    @property
    def cards(self) -> list[Card]:
        return [c for part in self.parts for c in part.cards.values() if not c.outer]

    @property
    def edges(self) -> list[Edge]:
        """Joins inside the zone; those to an outer table cross zones."""
        return [
            edge
            for part in self.parts
            for edge in part.edges.values()
            if not (edge.left.outer or edge.right.outer)
        ]

    @property
    def others(self) -> list[MapCondition]:
        return [item for part in self.parts for item in part.others]

    @property
    def unplaced(self) -> list[str]:
        return list(dict.fromkeys(n for part in self.parts for n in part.unplaced))

    @property
    def entry(self) -> float:
        return self.y + HEAD / 2


@dataclass
class Link:
    """The rows of one zone used in another, or compared with its tables."""

    source: Zone
    zone: Zone
    card: Card | None
    # The subquery only reads a value of that table; its rows go elsewhere.
    outer: bool = False
    path: str = ""

    @property
    def start(self) -> float:
        return self.source.entry + (8 if self.outer else 0)

    @property
    def target(self) -> str:
        return self.card.id if self.card else self.zone.id

    @property
    def y(self) -> float:
        return self.card.middle if self.card else self.zone.entry


@dataclass
class Diagram:
    zones: list[Zone]
    links: list[Link]
    width: float = 0
    height: float = 0


class _Block:
    def __init__(self, report: Report, block: MapBlock, tables: dict) -> None:
        self.report = report
        self.block = block
        self.cards: dict[str, Card] = {}
        self.edges: dict[frozenset, Edge] = {}
        self.others: list[MapCondition] = []
        self.unplaced: dict[str, None] = {}
        self.owners: dict[str, tuple[Card, str]] = {}
        for table in tables.values():
            if table.block == block.id:
                card = Card(table.id, table, False)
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
        card = self.cards.setdefault(table.id, Card(table.id, table, True))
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


def _zones(blocks: list[_Block]) -> dict[str, Zone]:
    zones: dict[str, Zone] = {}
    for part in blocks:
        name = part.block.group
        zone = zones.setdefault(name, Zone(f"map-{name}", part.block))
        zone.parts.append(part)
    return zones


def _links(report: Report, zones: dict[str, Zone]) -> list[Link]:
    zone_of = {part.block.id: z for z in zones.values() for part in z.parts}
    cards = {card.id: card for zone in zones.values() for card in zone.cards}
    outer = {scope.id: scope.outer for scope in report.scopes}
    links: dict[tuple[str, str], Link] = {}

    def add(source: Zone, zone: Zone, card: Card | None, outer: bool = False) -> None:
        if source is not zone:
            link = Link(source, zone, card, outer)
            links.setdefault((source.id, link.target), link)

    for zone in zones.values():
        for card in zone.cards:
            if card.table.reads in zone_of:
                add(zone_of[card.table.reads], zone, card)
    for zone in zones.values():
        for part in zone.parts:
            for card in part.cards.values():
                if card.outer:
                    add(zone, zone_of[card.table.block], cards[card.id], True)
    used = {link.source.id for link in links.values()}
    for zone in zones.values():
        if zone.id in used or zone.block.kind != "SUBQUERY":
            continue
        # A subquery in an expression that compares with no outer table.
        scope = outer.get(zone.block.id)
        while scope is not None and scope not in zone_of:
            scope = outer.get(scope)
        if scope is not None:
            add(zone, zone_of[scope], None)
    return list(links.values())


def _set_depths(zones: list[Zone], links: list[Link]) -> None:
    """The main query is rightmost; a zone stands left of all that use it."""
    for _ in zones:
        moved = False
        for link in links:
            if link.source.depth <= link.zone.depth < len(zones):
                link.source.depth = link.zone.depth + 1
                moved = True
        if not moved:
            break
    for zone in zones:
        if zone.depth == 0 and zone.block.kind != "MAIN":
            zone.depth = 1


def _fill(zone: Zone) -> None:
    """Stack the cards and draw the joins as brackets on their right."""
    y = HEAD
    names = [_width(zone.block.name), _width(zone.block.clause)]
    zone.w = 110 + sum(names)
    for at, part in enumerate(zone.parts):
        if at:
            zone.dividers.append(y)
            y += PART
        for card in part.cards.values():
            if card.outer:
                continue
            card.x, card.y = PAD, y
            card.w = max(150, 1.1 * _width(card.title) + _width(card.table.alias) + 44)
            y += CARD + CARD_GAP
    zone.h = y - CARD_GAP + PAD
    width = max(card.w for card in zone.cards)
    for card in zone.cards:
        card.w = width
    room = _join(zone)
    zone.w = max(zone.w, PAD * 2 + width + room)
    for card in zone.cards:
        card.w = zone.w - PAD * 2 - room


def _join(zone: Zone) -> float:
    """Draw the joins right of the cards; returns the space they take."""
    touching: dict[str, int] = {}
    lanes: list[list[tuple[float, float]]] = []
    edges = sorted(zone.edges, key=lambda e: abs(e.left.y - e.right.y))
    for edge in edges:
        ends = []
        for card in (edge.left, edge.right):
            count = touching.get(card.id, 0)
            touching[card.id] = count + 1
            # 0, 6, -6, 12, -12, 0 ...: lines on one card stay apart.
            step = count % 5
            ends.append(card.middle + (step + 1) // 2 * 6 * (1 if step % 2 else -1))
        top, bottom = min(ends), max(ends)
        lane = next(
            (
                at
                for at, spans in enumerate(lanes)
                if all(bottom + 3 < low or top - 3 > high for low, high in spans)
            ),
            len(lanes),
        )
        if lane == len(lanes):
            lanes.append([])
        lanes[lane].append((top, bottom))
        start = PAD + edge.left.w
        edge.path = f"M{start:g} {ends[0]:g}h{10 + LANE * lane}V{ends[1]:g}H{start:g}"
    return 10 + LANE * (len(lanes) - 1) + 6 if lanes else 0


def _place(zones: list[Zone], links: list[Link]) -> list[list[Zone]]:
    columns: list[list[Zone]] = [[] for _ in range(max(z.depth for z in zones) + 1)]
    for zone in zones:
        columns[zone.depth].append(zone)
    for column in columns:
        # Beside what uses it, so the lines stay short.
        wanted = {}
        for zone in column:
            ys = [
                link.zone.y + (link.card.middle if link.card else HEAD / 2)
                for link in links
                if link.source is zone and link.zone.depth < zone.depth
            ]
            wanted[zone.id] = sum(ys) / len(ys) if ys else 0
        column.sort(key=lambda zone: wanted[zone.id])
        y = 0.0
        for zone in column:
            zone.y = y
            y += zone.h + ZONE_GAP
        shift = sum(wanted[z.id] - z.y - z.h / 2 for z in column) / (len(column) or 1)
        for zone in column:
            zone.y += shift
    top = min(zone.y for zone in zones) - MARGIN - ZONE_GAP / 2
    for zone in zones:
        zone.y -= top
    return [column for column in columns if column]


def _crossings(order: tuple[tuple[float, float], ...]) -> int:
    """Crossings of lines (y before, y after) that turn in this order."""
    return sum(
        (min(first) < second[0] < max(first)) + (min(second) < first[1] < max(second))
        for first, second in combinations(order, 2)
    )


def _untangle(
    links: list[Link], turns: dict[int, list[tuple[int, float]]], level: dict[str, int]
) -> None:
    """Reorder the turns between two columns so that fewer lines cross."""
    gutters: dict[int, list[tuple[list[tuple[int, float]], int, float]]] = {}
    for link in links:
        before = link.start
        for at, (_, y) in enumerate(turns[id(link)]):
            gutter = level[link.source.id] - 1 - at
            gutters.setdefault(gutter, []).append((turns[id(link)], at, before))
            before = y
    for lines in gutters.values():
        if len(lines) > 6:
            continue
        lines.sort(key=lambda line: line[0][line[1]][0])
        best = min(
            permutations(lines),
            key=lambda order: _crossings(
                tuple((before, route[at][1]) for route, at, before in order)
            ),
        )
        for lane, (route, at, _) in enumerate(best):
            route[at] = (lane, route[at][1])


def _route(columns: list[list[Zone]], links: list[Link]) -> float:
    """Set each column's x and lead the lines through the space between zones."""
    level = {zone.id: at for at, column in enumerate(columns) for zone in column}
    lanes: list[int] = [0] * len(columns)
    passing: dict[tuple[int, int], int] = {}
    turns: dict[int, list[tuple[int, float]]] = {}
    for link in sorted(links, key=lambda link: link.y + link.zone.y):
        y = link.start
        route = []
        goal = link.zone.y + (link.card.middle if link.card else HEAD / 2)
        if link.outer:
            goal += 8
        for at in range(level[link.source.id] - 1, level[link.zone.id] - 1, -1):
            # Lane between column at + 1 and column at, then the way across.
            lane = lanes[at]
            lanes[at] += 1
            if at > level[link.zone.id]:
                column = columns[at]
                gaps = [column[0].y - ZONE_GAP / 2]
                gaps += [zone.y + zone.h + ZONE_GAP / 2 for zone in column]
                nearest = min(range(len(gaps)), key=lambda g: abs(gaps[g] - y))
                count = passing.get((at, nearest), 0)
                passing[at, nearest] = count + 1
                step = count % 5
                y = gaps[nearest] + (step + 1) // 2 * 5 * (1 if step % 2 else -1)
            else:
                y = goal
            route.append((lane, y))
        turns[id(link)] = route
    _untangle(links, turns, level)
    x = float(MARGIN)
    gutters: dict[int, float] = {}
    for at in range(len(columns) - 1, -1, -1):
        width = max(zone.w for zone in columns[at])
        for zone in columns[at]:
            zone.x = x
            for card in zone.cards:
                card.w += width - zone.w
            zone.w = width
            _join(zone)
        x += width
        if at:
            gutters[at - 1] = x + 14
            x += 30 + LANE * lanes[at - 1]
    for link in links:
        source = link.source
        path = f"M{source.x + source.w:g} {link.start:g}"
        at = level[source.id] - 1
        for lane, y in turns[id(link)]:
            path += f"H{gutters[at] + LANE * lane:g}V{y:g}"
            at -= 1
        link.path = path + f"H{link.zone.x + (PAD if link.card else 0) - 1:g}"
    return x


def build_diagram(report: Report) -> Diagram | None:
    table_map = report.table_map
    if table_map is None or not table_map.blocks:
        return None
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
    for block in blocks.values():
        block.connect()
    by_name = _zones(list(blocks.values()))
    zones = list(by_name.values())
    links = _links(report, by_name)
    _set_depths(zones, links)
    for zone in zones:
        _fill(zone)
    columns = _place(zones, links)
    # Zones took their final y; a line back to the same or a later column is
    # only possible in a recursive query and is told in the panel instead.
    level = {zone.id: at for at, column in enumerate(columns) for zone in column}
    links = [link for link in links if level[link.source.id] > level[link.zone.id]]
    width = _route(columns, links)
    height = max(zone.y + zone.h for zone in zones) + ZONE_GAP / 2
    return Diagram(zones, links, width + MARGIN, height + MARGIN)
