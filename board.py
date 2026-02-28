"""
board.py - Catan Board Implementation
Graph theory based hex grid: Nodes=Intersections, Edges=Paths, Faces=Hexes
"""
import random
import math
from collections import defaultdict

# ============================================================
# Constants
# ============================================================
RESOURCE_TYPES = ['brick', 'lumber', 'ore', 'grain', 'wool']

TERRAIN_INFO = {
    'hills':     {'resource': 'brick',  'color': (184, 111, 80),  'count': 3},
    'forest':    {'resource': 'lumber', 'color': (34, 120, 34),   'count': 4},
    'mountains': {'resource': 'ore',    'color': (136, 140, 141), 'count': 3},
    'fields':    {'resource': 'grain',  'color': (228, 189, 39),  'count': 4},
    'pasture':   {'resource': 'wool',   'color': (130, 196, 107), 'count': 4},
    'desert':    {'resource': None,     'color': (222, 205, 160), 'count': 1},
}

NUMBER_TOKENS = [2, 3, 3, 4, 4, 5, 5, 6, 6, 8, 8, 9, 9, 10, 10, 11, 11, 12]

NUMBER_DOTS = {2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 8: 5, 9: 4, 10: 3, 11: 2, 12: 1}

PORT_TYPES = ['3:1', '3:1', '3:1', '3:1', 'brick', 'lumber', 'ore', 'grain', 'wool']

BUILDING_COSTS = {
    'road':       {'brick': 1, 'lumber': 1},
    'settlement': {'brick': 1, 'lumber': 1, 'wool': 1, 'grain': 1},
    'city':       {'ore': 3, 'grain': 2},
    'dev_card':   {'ore': 1, 'grain': 1, 'wool': 1},
}

PIECE_LIMITS = {'road': 15, 'settlement': 5, 'city': 4}

DEV_CARD_DECK = (
    ['knight'] * 14 +
    ['road_building'] * 2 +
    ['year_of_plenty'] * 2 +
    ['monopoly'] * 2 +
    ['victory_point'] * 5
)

RESOURCE_COLORS = {
    'brick':  (178, 34, 34),
    'lumber': (34, 100, 34),
    'ore':    (105, 105, 105),
    'grain':  (218, 165, 32),
    'wool':   (200, 200, 200),
}

PLAYER_COLORS = [
    (220, 50, 50),    # Red (Human)
    (50, 100, 220),   # Blue (AI 1)
    (240, 240, 240),  # White (AI 2)
    (240, 160, 40),   # Orange (AI 3)
]

PLAYER_NAMES = ['You', 'AI Blue', 'AI White', 'AI Orange']

HEX_DIRECTIONS = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]


# ============================================================
# HexTile
# ============================================================
class HexTile:
    def __init__(self, q, r, terrain):
        self.q = q
        self.r = r
        self.terrain = terrain
        self.resource = TERRAIN_INFO[terrain]['resource']
        self.color = TERRAIN_INFO[terrain]['color']
        self.number = None
        self.has_robber = (terrain == 'desert')

    def dot_count(self):
        if self.number is None:
            return 0
        return NUMBER_DOTS.get(self.number, 0)


# ============================================================
# Board
# ============================================================
class Board:
    HEX_SIZE = 52

    def __init__(self):
        self.hexes = {}
        self.vertices = {}
        self.edges = {}
        self.vertex_adjacency = defaultdict(set)
        self.hex_vertices = {}
        self.robber_hex = None
        self.dev_card_deck = []
        self.port_edges = []

        self._pos_to_vid = {}
        self._next_vid = 0

        self._generate_board()
        self._build_graph()
        self._assign_ports()
        self._init_dev_cards()

    # ----------------------------------------------------------
    # Board generation
    # ----------------------------------------------------------
    def _generate_board(self):
        positions = []
        for q in range(-2, 3):
            for r in range(-2, 3):
                if abs(q + r) <= 2:
                    positions.append((q, r))

        terrains = []
        for terrain, info in TERRAIN_INFO.items():
            terrains.extend([terrain] * info['count'])
        random.shuffle(terrains)

        for i, (q, r) in enumerate(positions):
            self.hexes[(q, r)] = HexTile(q, r, terrains[i])
            if terrains[i] == 'desert':
                self.robber_hex = (q, r)

        spiral = self._get_spiral_order()
        non_desert = [pos for pos in spiral if self.hexes[pos].terrain != 'desert']
        tokens = list(NUMBER_TOKENS)

        # Shuffle tokens, try to avoid 6 and 8 adjacent
        best_tokens = list(tokens)
        best_violations = 999
        for _ in range(200):
            random.shuffle(tokens)
            violations = 0
            for i, pos in enumerate(non_desert):
                if tokens[i] in (6, 8):
                    for j, pos2 in enumerate(non_desert):
                        if j > i and tokens[j] in (6, 8):
                            if self._are_adjacent(pos, pos2):
                                violations += 1
            if violations < best_violations:
                best_violations = violations
                best_tokens = list(tokens)
            if violations == 0:
                break

        for i, pos in enumerate(non_desert):
            self.hexes[pos].number = best_tokens[i]

    def _get_spiral_order(self):
        spiral = []
        for ring in range(2, 0, -1):
            q, r = 0, -ring
            for d in range(6):
                for _ in range(ring):
                    if (q, r) in self.hexes:
                        spiral.append((q, r))
                    dq, dr = HEX_DIRECTIONS[d]
                    q, r = q + dq, r + dr
        spiral.append((0, 0))
        return spiral

    def _are_adjacent(self, pos1, pos2):
        dq = pos2[0] - pos1[0]
        dr = pos2[1] - pos1[1]
        return (dq, dr) in HEX_DIRECTIONS

    # ----------------------------------------------------------
    # Coordinate helpers
    # ----------------------------------------------------------
    def hex_center(self, q, r):
        x = self.HEX_SIZE * math.sqrt(3) * (q + r / 2.0)
        y = self.HEX_SIZE * 1.5 * r
        return (x, y)

    def hex_corners(self, q, r):
        cx, cy = self.hex_center(q, r)
        corners = []
        for i in range(6):
            angle = math.radians(60 * i - 90)
            vx = cx + self.HEX_SIZE * math.cos(angle)
            vy = cy + self.HEX_SIZE * math.sin(angle)
            corners.append((vx, vy))
        return corners

    # ----------------------------------------------------------
    # Graph building
    # ----------------------------------------------------------
    def _get_or_create_vertex(self, x, y):
        key = (round(x * 10), round(y * 10))
        if key not in self._pos_to_vid:
            vid = self._next_vid
            self._next_vid += 1
            self._pos_to_vid[key] = vid
            self.vertices[vid] = {
                'pos': (x, y),
                'hexes': set(),
                'building': None,
                'player': None,
                'port': None,
            }
        return self._pos_to_vid[key]

    def _build_graph(self):
        for (q, r) in self.hexes:
            vids = []
            for i in range(6):
                angle = math.radians(60 * i - 90)
                cx, cy = self.hex_center(q, r)
                vx = cx + self.HEX_SIZE * math.cos(angle)
                vy = cy + self.HEX_SIZE * math.sin(angle)
                vid = self._get_or_create_vertex(vx, vy)
                self.vertices[vid]['hexes'].add((q, r))
                vids.append(vid)
            self.hex_vertices[(q, r)] = vids

            for i in range(6):
                v1 = vids[i]
                v2 = vids[(i + 1) % 6]
                edge_key = (min(v1, v2), max(v1, v2))
                if edge_key not in self.edges:
                    self.edges[edge_key] = {
                        'building': None,
                        'player': None,
                        'port': None,
                    }
                self.vertex_adjacency[v1].add(v2)
                self.vertex_adjacency[v2].add(v1)

    # ----------------------------------------------------------
    # Ports
    # ----------------------------------------------------------
    def _assign_ports(self):
        edge_hex_count = defaultdict(int)
        for (q, r), vids in self.hex_vertices.items():
            for i in range(6):
                v1, v2 = vids[i], vids[(i + 1) % 6]
                ek = (min(v1, v2), max(v1, v2))
                edge_hex_count[ek] += 1

        coastal_edges = [e for e, c in edge_hex_count.items() if c == 1]

        # Build coastal adjacency to traverse as a loop
        coastal_adj = defaultdict(list)
        for v1, v2 in coastal_edges:
            coastal_adj[v1].append(v2)
            coastal_adj[v2].append(v1)

        ordered = []
        if coastal_edges:
            start_v = coastal_edges[0][0]
            current = start_v
            visited = set()
            while True:
                best = None
                for n in coastal_adj[current]:
                    ek = (min(current, n), max(current, n))
                    if ek not in visited:
                        best = n
                        break
                if best is None:
                    break
                ek = (min(current, best), max(current, best))
                visited.add(ek)
                ordered.append(ek)
                current = best
                if current == start_v:
                    break

        n_coastal = len(ordered)
        if n_coastal == 0:
            return

        n_ports = min(9, n_coastal)
        port_indices = [int(i * n_coastal / n_ports) for i in range(n_ports)]

        port_types = list(PORT_TYPES[:n_ports])
        random.shuffle(port_types)

        self.port_edges = []
        for i, idx in enumerate(port_indices):
            edge = ordered[idx]
            v1, v2 = edge
            pt = port_types[i]
            self.vertices[v1]['port'] = pt
            self.vertices[v2]['port'] = pt
            self.edges[edge]['port'] = pt
            self.port_edges.append((edge, pt))

    # ----------------------------------------------------------
    # Development cards
    # ----------------------------------------------------------
    def _init_dev_cards(self):
        self.dev_card_deck = list(DEV_CARD_DECK)
        random.shuffle(self.dev_card_deck)

    def draw_dev_card(self):
        if self.dev_card_deck:
            return self.dev_card_deck.pop()
        return None

    # ----------------------------------------------------------
    # Resource production
    # ----------------------------------------------------------
    def produce_resources(self, roll):
        """Return {player_idx: {resource: amount}} for a dice roll."""
        production = defaultdict(lambda: defaultdict(int))

        for (q, r), hex_tile in self.hexes.items():
            if hex_tile.number != roll or hex_tile.has_robber or not hex_tile.resource:
                continue
            for vid in self.hex_vertices.get((q, r), []):
                v = self.vertices[vid]
                if v['building'] == 'settlement':
                    production[v['player']][hex_tile.resource] += 1
                elif v['building'] == 'city':
                    production[v['player']][hex_tile.resource] += 2

        return dict(production)

    # ----------------------------------------------------------
    # Valid build locations
    # ----------------------------------------------------------
    def get_valid_settlement_spots(self, player_idx, initial_placement=False):
        valid = []
        for vid, v in self.vertices.items():
            if v['building'] is not None:
                continue
            # Distance rule
            if any(self.vertices[adj]['building'] is not None
                   for adj in self.vertex_adjacency[vid]):
                continue
            if initial_placement:
                # Must be on at least one hex
                if not v['hexes']:
                    continue
                valid.append(vid)
            else:
                # Must connect to player's road
                has_road = False
                for adj in self.vertex_adjacency[vid]:
                    ek = (min(vid, adj), max(vid, adj))
                    if self.edges[ek]['player'] == player_idx:
                        has_road = True
                        break
                if has_road:
                    valid.append(vid)
        return valid

    def get_valid_road_spots(self, player_idx, from_vertex=None):
        valid = []
        for edge_key, edge in self.edges.items():
            if edge['building'] is not None:
                continue
            v1, v2 = edge_key

            if from_vertex is not None:
                if v1 != from_vertex and v2 != from_vertex:
                    continue
                valid.append(edge_key)
            else:
                connected = False
                for v in [v1, v2]:
                    if self.vertices[v]['player'] == player_idx:
                        connected = True
                        break
                    # Opponent building blocks connection
                    if (self.vertices[v]['building'] is not None and
                            self.vertices[v]['player'] != player_idx):
                        continue
                    for adj in self.vertex_adjacency[v]:
                        adj_ek = (min(v, adj), max(v, adj))
                        if adj_ek != edge_key and self.edges[adj_ek]['player'] == player_idx:
                            connected = True
                            break
                    if connected:
                        break
                if connected:
                    valid.append(edge_key)
        return valid

    def get_valid_city_spots(self, player_idx):
        return [vid for vid, v in self.vertices.items()
                if v['building'] == 'settlement' and v['player'] == player_idx]

    # ----------------------------------------------------------
    # Build actions
    # ----------------------------------------------------------
    def place_settlement(self, vid, player_idx):
        self.vertices[vid]['building'] = 'settlement'
        self.vertices[vid]['player'] = player_idx

    def place_city(self, vid, player_idx):
        self.vertices[vid]['building'] = 'city'
        self.vertices[vid]['player'] = player_idx

    def place_road(self, edge_key, player_idx):
        self.edges[edge_key]['building'] = 'road'
        self.edges[edge_key]['player'] = player_idx

    # ----------------------------------------------------------
    # Robber
    # ----------------------------------------------------------
    def move_robber(self, new_hex):
        if self.robber_hex:
            self.hexes[self.robber_hex].has_robber = False
        self.robber_hex = new_hex
        self.hexes[new_hex].has_robber = True

    def get_robber_targets(self, new_hex, current_player):
        """Get players adjacent to a hex that can be stolen from."""
        targets = set()
        for vid in self.hex_vertices.get(new_hex, []):
            v = self.vertices[vid]
            if v['player'] is not None and v['player'] != current_player:
                targets.add(v['player'])
        return list(targets)

    # ----------------------------------------------------------
    # Longest road (DFS)
    # ----------------------------------------------------------
    def calculate_longest_road(self, player_idx):
        player_roads = set()
        for ek, edge in self.edges.items():
            if edge['player'] == player_idx:
                player_roads.add(ek)

        if not player_roads:
            return 0

        road_vertices = set()
        for v1, v2 in player_roads:
            road_vertices.add(v1)
            road_vertices.add(v2)

        max_length = [0]

        def dfs(vertex, visited_edges, length):
            max_length[0] = max(max_length[0], length)
            for adj in self.vertex_adjacency[vertex]:
                ek = (min(vertex, adj), max(vertex, adj))
                if ek in player_roads and ek not in visited_edges:
                    # Opponent building blocks passage
                    if (self.vertices[adj]['building'] is not None and
                            self.vertices[adj]['player'] != player_idx):
                        visited_edges.add(ek)
                        max_length[0] = max(max_length[0], length + 1)
                        visited_edges.remove(ek)
                        continue
                    visited_edges.add(ek)
                    dfs(adj, visited_edges, length + 1)
                    visited_edges.remove(ek)

        for start in road_vertices:
            dfs(start, set(), 0)

        return max_length[0]

    # ----------------------------------------------------------
    # Port trade ratios
    # ----------------------------------------------------------
    def get_player_port_ratios(self, player_idx):
        ratios = {r: 4 for r in RESOURCE_TYPES}
        for vid, v in self.vertices.items():
            if v['player'] == player_idx and v['port'] is not None:
                if v['port'] == '3:1':
                    for r in RESOURCE_TYPES:
                        ratios[r] = min(ratios[r], 3)
                elif v['port'] in RESOURCE_TYPES:
                    ratios[v['port']] = min(ratios[v['port']], 2)
        return ratios

    # ----------------------------------------------------------
    # Utility
    # ----------------------------------------------------------
    def get_hex_at_pixel(self, px, py, offset_x=0, offset_y=0):
        """Find which hex contains a pixel position."""
        best = None
        best_dist = float('inf')
        for (q, r), hex_tile in self.hexes.items():
            cx, cy = self.hex_center(q, r)
            cx += offset_x
            cy += offset_y
            dist = math.hypot(px - cx, py - cy)
            if dist < self.HEX_SIZE * 0.9 and dist < best_dist:
                best = (q, r)
                best_dist = dist
        return best

    def get_vertex_at_pixel(self, px, py, offset_x=0, offset_y=0, threshold=15):
        """Find closest vertex to a pixel position."""
        best = None
        best_dist = float('inf')
        for vid, v in self.vertices.items():
            vx, vy = v['pos']
            vx += offset_x
            vy += offset_y
            dist = math.hypot(px - vx, py - vy)
            if dist < threshold and dist < best_dist:
                best = vid
                best_dist = dist
        return best

    def get_edge_at_pixel(self, px, py, offset_x=0, offset_y=0, threshold=12):
        """Find closest edge to a pixel position."""
        best = None
        best_dist = float('inf')
        for ek in self.edges:
            v1, v2 = ek
            x1, y1 = self.vertices[v1]['pos']
            x2, y2 = self.vertices[v2]['pos']
            mx = (x1 + x2) / 2 + offset_x
            my = (y1 + y2) / 2 + offset_y
            dist = math.hypot(px - mx, py - my)
            if dist < threshold and dist < best_dist:
                best = ek
                best_dist = dist
        return best

    def get_initial_resources(self, vid):
        """Get resources for a settlement during setup (second placement)."""
        resources = defaultdict(int)
        v = self.vertices[vid]
        for (q, r) in v['hexes']:
            ht = self.hexes[(q, r)]
            if ht.resource:
                resources[ht.resource] += 1
        return dict(resources)
