"""
player.py - Player class for Catan
Manages resources, development cards, VP score, and building pieces.
"""
from board import RESOURCE_TYPES, BUILDING_COSTS, PIECE_LIMITS, PLAYER_COLORS, PLAYER_NAMES


class Player:
    def __init__(self, index, is_human=False):
        self.index = index
        self.name = PLAYER_NAMES[index]
        self.color = PLAYER_COLORS[index]
        self.is_human = is_human

        # Resources
        self.resources = {r: 0 for r in RESOURCE_TYPES}

        # Development cards
        self.dev_cards = []
        self.played_knights = 0
        self.dev_card_played_this_turn = False
        self.new_dev_cards = []  # Cards bought this turn (can't play)

        # Buildings placed
        self.settlements_placed = 0
        self.cities_placed = 0
        self.roads_placed = 0

        # Special cards
        self.has_longest_road = False
        self.has_largest_army = False

    # ----------------------------------------------------------
    # Resources
    # ----------------------------------------------------------
    def add_resource(self, resource, amount=1):
        if resource and amount > 0:
            self.resources[resource] += amount

    def remove_resource(self, resource, amount=1):
        if resource:
            self.resources[resource] = max(0, self.resources[resource] - amount)

    def total_resources(self):
        return sum(self.resources.values())

    def has_resources(self, cost):
        return all(self.resources.get(r, 0) >= amt for r, amt in cost.items())

    # ----------------------------------------------------------
    # Building
    # ----------------------------------------------------------
    def can_afford(self, building_type):
        cost = BUILDING_COSTS.get(building_type)
        if not cost:
            return False
        return self.has_resources(cost)

    def pay_for(self, building_type):
        cost = BUILDING_COSTS.get(building_type)
        if cost:
            for r, amt in cost.items():
                self.resources[r] -= amt

    def has_pieces(self, piece_type):
        if piece_type == 'road':
            return self.roads_placed < PIECE_LIMITS['road']
        elif piece_type == 'settlement':
            return self.settlements_placed < PIECE_LIMITS['settlement']
        elif piece_type == 'city':
            return self.cities_placed < PIECE_LIMITS['city']
        return False

    def remaining_pieces(self, piece_type):
        if piece_type == 'road':
            return PIECE_LIMITS['road'] - self.roads_placed
        elif piece_type == 'settlement':
            return PIECE_LIMITS['settlement'] - self.settlements_placed
        elif piece_type == 'city':
            return PIECE_LIMITS['city'] - self.cities_placed
        return 0

    # ----------------------------------------------------------
    # Development cards
    # ----------------------------------------------------------
    def can_play_dev_card(self, card_type=None):
        if self.dev_card_played_this_turn:
            return False
        if card_type:
            playable = [c for c in self.dev_cards if c not in self.new_dev_cards]
            return card_type in playable
        return any(c not in self.new_dev_cards for c in self.dev_cards)

    def get_playable_dev_cards(self):
        playable = {}
        for card in self.dev_cards:
            if card not in self.new_dev_cards and card != 'victory_point':
                playable[card] = playable.get(card, 0) + 1
        return playable

    def play_dev_card(self, card_type):
        if card_type in self.dev_cards:
            self.dev_cards.remove(card_type)
            if card_type == 'knight':
                self.played_knights += 1
            self.dev_card_played_this_turn = True

    def end_turn_cards(self):
        """Move new dev cards to playable pool."""
        self.new_dev_cards.clear()
        self.dev_card_played_this_turn = False

    # ----------------------------------------------------------
    # Victory points
    # ----------------------------------------------------------
    def calculate_public_vp(self):
        vp = self.settlements_placed + self.cities_placed * 2
        if self.has_longest_road:
            vp += 2
        if self.has_largest_army:
            vp += 2
        return vp

    def calculate_total_vp(self):
        vp = self.calculate_public_vp()
        vp += sum(1 for c in self.dev_cards if c == 'victory_point')
        return vp

    def count_dev_card(self, card_type):
        return sum(1 for c in self.dev_cards if c == card_type)

    # ----------------------------------------------------------
    # Discard
    # ----------------------------------------------------------
    def must_discard(self):
        return self.total_resources() > 7

    def discard_count(self):
        return self.total_resources() // 2

    def __repr__(self):
        return f"Player({self.index}, {self.name}, VP={self.calculate_total_vp()})"
