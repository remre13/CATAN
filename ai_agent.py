"""
ai_agent.py - AI opponent logic for Catan
State machine evaluating board state for settlement placement, trading, robber, and building.
"""
import random
from collections import defaultdict
from board import (
    RESOURCE_TYPES, BUILDING_COSTS, NUMBER_DOTS, TERRAIN_INFO
)
from player import Player


class AIPlayer(Player):
    def __init__(self, index):
        super().__init__(index, is_human=False)
        self._build_priority = None

    # ----------------------------------------------------------
    # Initial placement
    # ----------------------------------------------------------
    def choose_initial_settlement(self, board, is_second=False):
        """Score intersections for initial settlement placement."""
        valid = board.get_valid_settlement_spots(self.index, initial_placement=True)
        if not valid:
            return None

        scores = {}
        for vid in valid:
            score = self._score_intersection(board, vid)
            # Bonus for resource diversity
            resources = set()
            for (q, r) in board.vertices[vid]['hexes']:
                res = board.hexes[(q, r)].resource
                if res:
                    resources.add(res)
            score += len(resources) * 2
            # Bonus for brick and lumber (essential early)
            for (q, r) in board.vertices[vid]['hexes']:
                res = board.hexes[(q, r)].resource
                if res in ('brick', 'lumber'):
                    score += 1.5
            # Port bonus
            if board.vertices[vid]['port']:
                score += 1.5
            scores[vid] = score

        # Pick best with some randomness
        sorted_vids = sorted(scores, key=scores.get, reverse=True)
        top = sorted_vids[:min(3, len(sorted_vids))]
        weights = [scores[v] for v in top]
        total = sum(weights)
        if total == 0:
            return random.choice(top)
        return random.choices(top, weights=weights, k=1)[0]

    def choose_initial_road(self, board, settlement_vid):
        """Choose road direction from settlement."""
        valid = board.get_valid_road_spots(self.index, from_vertex=settlement_vid)
        if not valid:
            return None

        # Prefer direction toward good future settlement spots
        best_edge = None
        best_score = -1
        for ek in valid:
            v1, v2 = ek
            other = v2 if v1 == settlement_vid else v1
            score = self._score_intersection(board, other)
            # Bonus for leading toward center of board
            ox, oy = board.vertices[other]['pos']
            dist_center = (ox ** 2 + oy ** 2) ** 0.5
            score += max(0, 200 - dist_center) / 50
            if score > best_score:
                best_score = score
                best_edge = ek

        return best_edge if best_edge else random.choice(valid)

    def _score_intersection(self, board, vid):
        """Heuristic score for an intersection based on adjacent hex probabilities."""
        score = 0
        for (q, r) in board.vertices[vid]['hexes']:
            ht = board.hexes[(q, r)]
            if ht.number:
                score += NUMBER_DOTS.get(ht.number, 0)
        return score

    # ----------------------------------------------------------
    # Turn actions
    # ----------------------------------------------------------
    def choose_action(self, board, game):
        """Decide what to do during main phase. Returns list of actions."""
        actions = []

        # Plan what to build
        self._update_build_priority(board)

        # Try to build city first (highest VP value)
        if (self.can_afford('city') and self.has_pieces('city') and
                board.get_valid_city_spots(self.index)):
            actions.append(('build_city', None))
            return actions

        # Try to build settlement
        if (self.can_afford('settlement') and self.has_pieces('settlement') and
                board.get_valid_settlement_spots(self.index)):
            actions.append(('build_settlement', None))
            return actions

        # Try bank trade to afford priority build
        trade = self._try_bank_trade(board)
        if trade:
            actions.append(('bank_trade', trade))
            return actions

        # Build road toward good spots
        if (self.can_afford('road') and self.has_pieces('road') and
                board.get_valid_road_spots(self.index)):
            actions.append(('build_road', None))
            return actions

        # Buy dev card
        if self.can_afford('dev_card') and board.dev_card_deck:
            actions.append(('buy_dev_card', None))
            return actions

        # Bank trade if hand is getting big
        if self.total_resources() >= 6:
            trade = self._try_bank_trade_any(board)
            if trade:
                actions.append(('bank_trade', trade))
                return actions

        return []

    def choose_build_settlement(self, board):
        """Choose where to build a settlement."""
        valid = board.get_valid_settlement_spots(self.index)
        if not valid:
            return None
        scores = {vid: self._score_intersection(board, vid) for vid in valid}
        best = max(scores, key=scores.get)
        return best

    def choose_build_city(self, board):
        """Choose which settlement to upgrade."""
        valid = board.get_valid_city_spots(self.index)
        if not valid:
            return None
        # Upgrade the highest-producing settlement
        scores = {}
        for vid in valid:
            scores[vid] = self._score_intersection(board, vid)
        return max(scores, key=scores.get)

    def choose_build_road(self, board):
        """Choose where to build a road."""
        valid = board.get_valid_road_spots(self.index)
        if not valid:
            return None

        # Prefer roads that lead toward good settlement spots
        best_edge = None
        best_score = -1
        for ek in valid:
            v1, v2 = ek
            # Score both endpoints
            s1 = self._score_intersection(board, v1)
            s2 = self._score_intersection(board, v2)
            # Check if either end could become a settlement
            for v in [v1, v2]:
                if board.vertices[v]['building'] is None:
                    can_settle = all(
                        board.vertices[adj]['building'] is None
                        for adj in board.vertex_adjacency[v]
                    )
                    if can_settle:
                        s1 += 3
            score = s1 + s2
            if score > best_score:
                best_score = score
                best_edge = ek

        return best_edge if best_edge else random.choice(valid)

    # ----------------------------------------------------------
    # Dev card play
    # ----------------------------------------------------------
    def should_play_knight(self, board, players):
        """Decide whether to play a knight card before rolling."""
        if not self.can_play_dev_card('knight'):
            return False
        # Play if we can get largest army, or robber is on our hex
        knight_count = self.played_knights + 1
        # Check if this gets us largest army
        current_largest = max((p.played_knights for p in players), default=0)
        if knight_count >= 3 and knight_count > current_largest:
            return True
        # Play if robber hurts us
        if board.robber_hex:
            for vid in board.hex_vertices.get(board.robber_hex, []):
                if board.vertices[vid]['player'] == self.index:
                    return True
        # Random chance to play
        return random.random() < 0.3

    def choose_dev_card_to_play(self, board, players):
        """Choose which dev card to play during main phase."""
        playable = self.get_playable_dev_cards()
        if not playable:
            return None

        # Prioritize: road_building > year_of_plenty > monopoly > knight
        if 'road_building' in playable and self.has_pieces('road'):
            return 'road_building'
        if 'year_of_plenty' in playable:
            return 'year_of_plenty'
        if 'monopoly' in playable:
            return 'monopoly'
        if 'knight' in playable:
            return 'knight'
        return None

    def choose_year_of_plenty_resource(self, board):
        """Choose a resource for Year of Plenty."""
        self._update_build_priority(board)
        needed = self._get_needed_resources()
        if needed:
            return needed[0]
        return random.choice(RESOURCE_TYPES)

    def choose_monopoly_resource(self, players):
        """Choose resource for Monopoly - pick what others have most of."""
        counts = defaultdict(int)
        for p in players:
            if p.index != self.index:
                for r, amt in p.resources.items():
                    counts[r] += amt
        if counts:
            return max(counts, key=counts.get)
        return random.choice(RESOURCE_TYPES)

    # ----------------------------------------------------------
    # Robber
    # ----------------------------------------------------------
    def choose_robber_hex(self, board, players):
        """Choose where to move the robber."""
        best_hex = None
        best_score = -1

        # Find leading player (by VP)
        leader = max((p for p in players if p.index != self.index),
                     key=lambda p: p.calculate_public_vp(), default=None)

        for (q, r), ht in board.hexes.items():
            if (q, r) == board.robber_hex:
                continue
            if ht.terrain == 'desert':
                continue

            score = 0
            dot_val = NUMBER_DOTS.get(ht.number, 0)

            # Check who has buildings here
            my_building = False
            for vid in board.hex_vertices.get((q, r), []):
                v = board.vertices[vid]
                if v['player'] == self.index:
                    my_building = True
                elif v['player'] is not None:
                    mult = 2 if v['building'] == 'city' else 1
                    score += dot_val * mult
                    if leader and v['player'] == leader.index:
                        score += 3  # Extra weight on leader

            if my_building:
                continue  # Don't rob ourselves

            if score > best_score:
                best_score = score
                best_hex = (q, r)

        if best_hex is None:
            # Fallback: any hex that's not our own
            candidates = [(q, r) for (q, r) in board.hexes
                          if (q, r) != board.robber_hex and board.hexes[(q, r)].terrain != 'desert']
            best_hex = random.choice(candidates) if candidates else board.robber_hex

        return best_hex

    def choose_steal_target(self, targets, players):
        """Choose who to steal from among adjacent players."""
        if not targets:
            return None
        # Steal from player with most resources or highest VP
        best = max(targets, key=lambda idx: (
            players[idx].calculate_public_vp(),
            players[idx].total_resources()
        ))
        return best

    # ----------------------------------------------------------
    # Discard
    # ----------------------------------------------------------
    def choose_discard(self, count):
        """Choose which cards to discard when having >7 on a 7 roll."""
        to_discard = {}
        remaining = count

        # Keep resources we need, discard excess
        needed = self._get_needed_resources()
        needed_set = set(needed)

        # First discard non-needed resources
        available = dict(self.resources)
        for r in RESOURCE_TYPES:
            if r not in needed_set and remaining > 0:
                amt = min(available.get(r, 0), remaining)
                if amt > 0:
                    to_discard[r] = amt
                    remaining -= amt

        # If still need to discard, discard from most abundant
        if remaining > 0:
            for r in sorted(RESOURCE_TYPES, key=lambda x: available.get(x, 0), reverse=True):
                already = to_discard.get(r, 0)
                can_discard = available.get(r, 0) - already
                amt = min(can_discard, remaining)
                if amt > 0:
                    to_discard[r] = to_discard.get(r, 0) + amt
                    remaining -= amt
                if remaining <= 0:
                    break

        return to_discard

    # ----------------------------------------------------------
    # Trading
    # ----------------------------------------------------------
    def _try_bank_trade(self, board):
        """Try to trade with bank to afford the priority building."""
        if self._build_priority is None:
            return None

        cost = BUILDING_COSTS.get(self._build_priority)
        if cost is None:
            return None

        ratios = board.get_player_port_ratios(self.index)

        # Find what we're missing
        for need_r, need_amt in cost.items():
            deficit = need_amt - self.resources.get(need_r, 0)
            if deficit > 0:
                # Try to find a resource to trade away
                for give_r in RESOURCE_TYPES:
                    if give_r == need_r:
                        continue
                    ratio = ratios[give_r]
                    available = self.resources.get(give_r, 0)
                    # Keep some for our own building needs
                    keep = cost.get(give_r, 0)
                    tradeable = available - keep
                    if tradeable >= ratio:
                        return {'give': give_r, 'give_amount': ratio,
                                'receive': need_r, 'receive_amount': 1}

        return None

    def _try_bank_trade_any(self, board):
        """Trade most abundant resource for most needed."""
        ratios = board.get_player_port_ratios(self.index)
        needed = self._get_needed_resources()

        # Find most abundant tradeable resource
        for give_r in sorted(RESOURCE_TYPES,
                             key=lambda r: self.resources.get(r, 0), reverse=True):
            ratio = ratios[give_r]
            if self.resources.get(give_r, 0) >= ratio:
                receive_r = needed[0] if needed else random.choice(
                    [r for r in RESOURCE_TYPES if r != give_r])
                return {'give': give_r, 'give_amount': ratio,
                        'receive': receive_r, 'receive_amount': 1}
        return None

    def evaluate_trade_offer(self, give_resources, receive_resources):
        """Evaluate whether to accept a domestic trade offer.
        give_resources: what AI would give {resource: amount}
        receive_resources: what AI would receive {resource: amount}
        """
        needed = set(self._get_needed_resources())
        giving_needed = sum(amt for r, amt in give_resources.items() if r in needed)
        receiving_needed = sum(amt for r, amt in receive_resources.items() if r in needed)

        # Accept if we receive more needed resources than we give
        if receiving_needed > giving_needed:
            return True

        # Accept if total received > total given and we don't need what we give
        total_give = sum(give_resources.values())
        total_receive = sum(receive_resources.values())
        if total_receive >= total_give and giving_needed == 0:
            return True

        return False

    # ----------------------------------------------------------
    # Internal helpers
    # ----------------------------------------------------------
    def _update_build_priority(self, board):
        """Determine what we should try to build next."""
        # Priority: city > settlement > dev_card > road
        if self.has_pieces('city') and board.get_valid_city_spots(self.index):
            self._build_priority = 'city'
        elif self.has_pieces('settlement') and board.get_valid_settlement_spots(self.index):
            self._build_priority = 'settlement'
        elif board.dev_card_deck:
            self._build_priority = 'dev_card'
        elif self.has_pieces('road') and board.get_valid_road_spots(self.index):
            self._build_priority = 'road'
        else:
            self._build_priority = None

    def _get_needed_resources(self):
        """Get list of resources needed for priority build."""
        if self._build_priority is None:
            return []
        cost = BUILDING_COSTS.get(self._build_priority, {})
        needed = []
        for r, amt in cost.items():
            deficit = amt - self.resources.get(r, 0)
            for _ in range(max(0, deficit)):
                needed.append(r)
        return needed
