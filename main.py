"""
main.py - Catan Game Loop and State Machine
States: Setup, Turn (PreRoll, Roll, Robber, MainPhase), End
"""
import sys
import random
import pygame
from board import Board, RESOURCE_TYPES, BUILDING_COSTS
from player import Player
from ai_agent import AIPlayer
from ui_renderer import UIRenderer


# AI turn delay (ms)
AI_DELAY = 400
AI_SETUP_DELAY = 300


class Game:
    def __init__(self):
        self.board = Board()
        self.players = [
            Player(0, is_human=True),
            AIPlayer(1),
            AIPlayer(2),
            AIPlayer(3),
        ]

        # State
        self.state = 'SETUP_SETTLEMENT'
        self.current_player_idx = 0
        self.dice_roll = None
        self.dice_values = (0, 0)
        self.winner = None

        # Setup tracking
        self.setup_order = [0, 1, 2, 3, 3, 2, 1, 0]
        self.setup_step = 0
        self.setup_round = 1  # 1 = forward, 2 = reverse
        self.last_settlement_vid = None

        # Turn tracking
        self.dev_card_played_this_turn = False
        self.valid_spots = []

        # UI dialog flags
        self.show_trade_dialog = False
        self.show_discard_dialog = False
        self.show_dev_card_dialog = False
        self.show_resource_select = False
        self.resource_select_title = ""
        self.resource_select_callback = None

        # Trade state
        self.trade_give = None
        self.trade_receive = None
        self.trade_give_rects = {}
        self.trade_recv_rects = {}
        self.trade_exec_rect = None
        self.trade_cancel_rect = None

        # Discard state
        self.discard_player = None
        self.discard_queue = []
        self.discard_selections = {}
        self.discard_rects = {}
        self.discard_confirm_rect = None

        # Dev card dialog
        self.dev_card_rects = {}
        self.dev_card_cancel_rect = None

        # Resource select
        self.resource_select_rects = {}
        self.year_of_plenty_count = 0

        # Longest road / Largest army
        self.longest_road_owner = None
        self.longest_road_length = 0
        self.largest_army_owner = None
        self.largest_army_count = 0

        # Game log
        self.game_log = ["Welcome to Catan!", "Setup phase begins..."]

        # AI timer
        self.ai_timer = 0

        # Start setup
        self.current_player_idx = self.setup_order[0]
        self._update_valid_spots()

    def log(self, msg):
        self.game_log.append(msg)
        if len(self.game_log) > 200:
            self.game_log = self.game_log[-100:]

    # ==========================================================
    # Main update (called each frame)
    # ==========================================================
    def update(self, dt):
        """Process AI turns and timed events. dt in ms."""
        player = self.players[self.current_player_idx]

        if self.state == 'GAME_OVER':
            return

        # Handle AI auto-discard
        if self.show_discard_dialog and self.discard_player and not self.discard_player.is_human:
            self.ai_timer += dt
            if self.ai_timer >= AI_DELAY:
                self.ai_timer = 0
                self._ai_discard()
            return

        if player.is_human:
            return

        # AI turn processing
        self.ai_timer += dt
        delay = AI_SETUP_DELAY if 'SETUP' in self.state else AI_DELAY

        if self.ai_timer < delay:
            return
        self.ai_timer = 0

        self._process_ai_turn()

    def _process_ai_turn(self):
        player = self.players[self.current_player_idx]
        if not isinstance(player, AIPlayer):
            return

        if self.state == 'SETUP_SETTLEMENT':
            is_second = self.setup_step >= 4
            vid = player.choose_initial_settlement(self.board, is_second)
            if vid is not None:
                self._place_setup_settlement(vid)

        elif self.state == 'SETUP_ROAD':
            edge = player.choose_initial_road(self.board, self.last_settlement_vid)
            if edge is not None:
                self._place_setup_road(edge)

        elif self.state == 'PRE_ROLL':
            # Optionally play knight
            if player.should_play_knight(self.board, self.players):
                self._play_knight(player)
            else:
                self._roll_dice()

        elif self.state == 'ROBBER_MOVE':
            hex_pos = player.choose_robber_hex(self.board, self.players)
            self._move_robber(hex_pos)

        elif self.state == 'ROBBER_STEAL':
            targets = self.board.get_robber_targets(self.board.robber_hex, self.current_player_idx)
            target_players = [i for i in targets if self.players[i].total_resources() > 0]
            if target_players:
                target = player.choose_steal_target(target_players, self.players)
                self._steal_from(target)
            else:
                self.state = 'MAIN_PHASE'

        elif self.state == 'MAIN_PHASE':
            # AI main phase: try actions
            # First check dev cards
            if not player.dev_card_played_this_turn:
                card = player.choose_dev_card_to_play(self.board, self.players)
                if card:
                    self._ai_play_dev_card(player, card)
                    return

            actions = player.choose_action(self.board, self)
            if actions:
                action_type, data = actions[0]
                self._execute_ai_action(player, action_type, data)
            else:
                self._end_turn()

        elif self.state == 'ROAD_BUILDING_1':
            edge = player.choose_build_road(self.board)
            if edge:
                self.board.place_road(edge, player.index)
                player.roads_placed += 1
                self.log(f"{player.name} places road (Road Building)")
                self.state = 'ROAD_BUILDING_2'
                self._update_valid_spots()
            else:
                self.state = 'MAIN_PHASE'

        elif self.state == 'ROAD_BUILDING_2':
            edge = player.choose_build_road(self.board)
            if edge:
                self.board.place_road(edge, player.index)
                player.roads_placed += 1
                self.log(f"{player.name} places road (Road Building)")
            self._update_longest_road()
            self.state = 'MAIN_PHASE'

    def _execute_ai_action(self, player, action_type, data):
        if action_type == 'build_city':
            vid = player.choose_build_city(self.board)
            if vid is not None:
                player.pay_for('city')
                self.board.place_city(vid, player.index)
                player.settlements_placed -= 1
                player.cities_placed += 1
                self.log(f"{player.name} upgrades to city")
                self._check_victory()

        elif action_type == 'build_settlement':
            vid = player.choose_build_settlement(self.board)
            if vid is not None:
                player.pay_for('settlement')
                self.board.place_settlement(vid, player.index)
                player.settlements_placed += 1
                self.log(f"{player.name} builds settlement")
                self._update_longest_road()
                self._check_victory()

        elif action_type == 'build_road':
            edge = player.choose_build_road(self.board)
            if edge is not None:
                player.pay_for('road')
                self.board.place_road(edge, player.index)
                player.roads_placed += 1
                self.log(f"{player.name} builds road")
                self._update_longest_road()

        elif action_type == 'buy_dev_card':
            card = self.board.draw_dev_card()
            if card:
                player.pay_for('dev_card')
                player.dev_cards.append(card)
                player.new_dev_cards.append(card)
                self.log(f"{player.name} buys development card")
                if card == 'victory_point':
                    self._check_victory()

        elif action_type == 'bank_trade':
            if data:
                give_r = data['give']
                give_amt = data['give_amount']
                recv_r = data['receive']
                if player.resources.get(give_r, 0) >= give_amt:
                    player.remove_resource(give_r, give_amt)
                    player.add_resource(recv_r, 1)
                    self.log(f"{player.name} trades {give_amt} {give_r} for 1 {recv_r}")

    def _ai_play_dev_card(self, player, card):
        if card == 'knight':
            self._play_knight(player)
        elif card == 'road_building':
            player.play_dev_card('road_building')
            self.log(f"{player.name} plays Road Building")
            self.state = 'ROAD_BUILDING_1'
            self._update_valid_spots()
        elif card == 'year_of_plenty':
            player.play_dev_card('year_of_plenty')
            r1 = player.choose_year_of_plenty_resource(self.board)
            r2 = player.choose_year_of_plenty_resource(self.board)
            player.add_resource(r1)
            player.add_resource(r2)
            self.log(f"{player.name} plays Year of Plenty ({r1}, {r2})")
        elif card == 'monopoly':
            player.play_dev_card('monopoly')
            res = player.choose_monopoly_resource(self.players)
            total = 0
            for p in self.players:
                if p.index != player.index:
                    amt = p.resources.get(res, 0)
                    p.remove_resource(res, amt)
                    total += amt
            player.add_resource(res, total)
            self.log(f"{player.name} plays Monopoly on {res} (took {total})")

    def _ai_discard(self):
        player = self.discard_player
        count = player.discard_count()
        to_discard = player.choose_discard(count)
        for r, amt in to_discard.items():
            player.remove_resource(r, amt)
        self.log(f"{player.name} discards {count} cards")
        self._next_discard()

    # ==========================================================
    # Click handling
    # ==========================================================
    def handle_click(self, pos):
        player = self.players[self.current_player_idx]

        # Dialog clicks take priority
        if self.show_trade_dialog:
            self._handle_trade_click(pos)
            return
        if self.show_discard_dialog:
            self._handle_discard_click(pos)
            return
        if self.show_dev_card_dialog:
            self._handle_dev_card_click(pos)
            return
        if self.show_resource_select:
            self._handle_resource_select_click(pos)
            return

        if not player.is_human:
            return

        # Button clicks
        from ui_renderer import UIRenderer
        btn = None
        # We need to check buttons - stored on renderer but we check rects
        # Instead, handle via game state

        # Check board clicks based on state
        if self.state == 'SETUP_SETTLEMENT':
            vid = self.board.get_vertex_at_pixel(pos[0], pos[1],
                                                  offset_x=410, offset_y=355)
            if vid is not None and vid in self.valid_spots:
                self._place_setup_settlement(vid)

        elif self.state == 'SETUP_ROAD':
            edge = self.board.get_edge_at_pixel(pos[0], pos[1],
                                                 offset_x=410, offset_y=355)
            if edge is not None and edge in self.valid_spots:
                self._place_setup_road(edge)

        elif self.state == 'PLACING_SETTLEMENT':
            vid = self.board.get_vertex_at_pixel(pos[0], pos[1],
                                                  offset_x=410, offset_y=355)
            if vid is not None and vid in self.valid_spots:
                player.pay_for('settlement')
                self.board.place_settlement(vid, player.index)
                player.settlements_placed += 1
                self.log(f"You built a settlement")
                self._update_longest_road()
                self.state = 'MAIN_PHASE'
                self.valid_spots = []
                self._check_victory()

        elif self.state == 'PLACING_CITY':
            vid = self.board.get_vertex_at_pixel(pos[0], pos[1],
                                                  offset_x=410, offset_y=355)
            if vid is not None and vid in self.valid_spots:
                player.pay_for('city')
                self.board.place_city(vid, player.index)
                player.settlements_placed -= 1
                player.cities_placed += 1
                self.log(f"You upgraded to city")
                self.state = 'MAIN_PHASE'
                self.valid_spots = []
                self._check_victory()

        elif self.state == 'PLACING_ROAD':
            edge = self.board.get_edge_at_pixel(pos[0], pos[1],
                                                 offset_x=410, offset_y=355)
            if edge is not None and edge in self.valid_spots:
                player.pay_for('road')
                self.board.place_road(edge, player.index)
                player.roads_placed += 1
                self.log(f"You built a road")
                self._update_longest_road()
                self.state = 'MAIN_PHASE'
                self.valid_spots = []

        elif self.state == 'ROAD_BUILDING_1':
            edge = self.board.get_edge_at_pixel(pos[0], pos[1],
                                                 offset_x=410, offset_y=355)
            if edge is not None and edge in self.valid_spots:
                self.board.place_road(edge, player.index)
                player.roads_placed += 1
                self.log(f"You place road (Road Building 1/2)")
                self.state = 'ROAD_BUILDING_2'
                self._update_valid_spots()

        elif self.state == 'ROAD_BUILDING_2':
            edge = self.board.get_edge_at_pixel(pos[0], pos[1],
                                                 offset_x=410, offset_y=355)
            if edge is not None and edge in self.valid_spots:
                self.board.place_road(edge, player.index)
                player.roads_placed += 1
                self.log(f"You place road (Road Building 2/2)")
                self._update_longest_road()
                self.state = 'MAIN_PHASE'
                self.valid_spots = []

        elif self.state == 'ROBBER_MOVE':
            hex_pos = self.board.get_hex_at_pixel(pos[0], pos[1],
                                                   offset_x=410, offset_y=355)
            if hex_pos is not None and hex_pos != self.board.robber_hex:
                self._move_robber(hex_pos)

        elif self.state == 'ROBBER_STEAL':
            # Click on a hex adjacent player's building
            vid = self.board.get_vertex_at_pixel(pos[0], pos[1],
                                                  offset_x=410, offset_y=355, threshold=20)
            if vid is not None:
                v = self.board.vertices[vid]
                if (v['player'] is not None and v['player'] != self.current_player_idx
                        and v['player'] in self._steal_targets):
                    self._steal_from(v['player'])

    def handle_button(self, action):
        """Handle button press from UI."""
        player = self.players[self.current_player_idx]
        if not player.is_human:
            return

        if action == 'roll_dice' and self.state == 'PRE_ROLL':
            self._roll_dice()

        elif action == 'build_road' and self.state == 'MAIN_PHASE':
            self.state = 'PLACING_ROAD'
            self._update_valid_spots()

        elif action == 'build_settlement' and self.state == 'MAIN_PHASE':
            self.state = 'PLACING_SETTLEMENT'
            self._update_valid_spots()

        elif action == 'build_city' and self.state == 'MAIN_PHASE':
            self.state = 'PLACING_CITY'
            self._update_valid_spots()

        elif action == 'buy_dev_card' and self.state == 'MAIN_PHASE':
            card = self.board.draw_dev_card()
            if card:
                player.pay_for('dev_card')
                player.dev_cards.append(card)
                player.new_dev_cards.append(card)
                self.log(f"You bought a dev card: {card.replace('_', ' ').title()}")
                if card == 'victory_point':
                    self._check_victory()

        elif action == 'play_dev_card':
            if self.state in ('PRE_ROLL', 'MAIN_PHASE'):
                self.show_dev_card_dialog = True

        elif action == 'trade' and self.state == 'MAIN_PHASE':
            self.show_trade_dialog = True
            self.trade_give = None
            self.trade_receive = None

        elif action == 'end_turn' and self.state == 'MAIN_PHASE':
            self._end_turn()

        elif action == 'cancel':
            self.state = 'MAIN_PHASE'
            self.valid_spots = []

    # ==========================================================
    # Setup phase
    # ==========================================================
    def _place_setup_settlement(self, vid):
        player = self.players[self.current_player_idx]
        self.board.place_settlement(vid, player.index)
        player.settlements_placed += 1
        self.last_settlement_vid = vid
        self.log(f"{player.name} places settlement")

        # Give resources for second settlement
        if self.setup_step >= 4:
            resources = self.board.get_initial_resources(vid)
            for r, amt in resources.items():
                player.add_resource(r, amt)

        self.state = 'SETUP_ROAD'
        self._update_valid_spots()

    def _place_setup_road(self, edge):
        player = self.players[self.current_player_idx]
        self.board.place_road(edge, player.index)
        player.roads_placed += 1
        self.log(f"{player.name} places road")

        self.setup_step += 1
        if self.setup_step >= len(self.setup_order):
            # Setup complete
            self.current_player_idx = 0
            self.state = 'PRE_ROLL'
            self.log("Setup complete! Game begins.")
            self.log(f"{self.players[0].name}'s turn")
            self.valid_spots = []
        else:
            self.current_player_idx = self.setup_order[self.setup_step]
            self.state = 'SETUP_SETTLEMENT'
            self._update_valid_spots()

    # ==========================================================
    # Dice rolling
    # ==========================================================
    def _roll_dice(self):
        d1 = random.randint(1, 6)
        d2 = random.randint(1, 6)
        self.dice_values = (d1, d2)
        self.dice_roll = d1 + d2
        player = self.players[self.current_player_idx]
        self.log(f"{player.name} rolled {self.dice_roll} ({d1}+{d2})")

        if self.dice_roll == 7:
            self._handle_seven()
        else:
            self._distribute_resources(self.dice_roll)
            self.state = 'MAIN_PHASE'

    def _distribute_resources(self, roll):
        production = self.board.produce_resources(roll)

        # Check for resource scarcity (bank limit)
        # In official rules: if bank can't supply all of a resource type, no one gets it
        # We simplify: just give resources (unlimited bank for now)
        for pidx, resources in production.items():
            player = self.players[pidx]
            for r, amt in resources.items():
                player.add_resource(r, amt)
            if resources:
                res_str = ", ".join(f"{amt} {r}" for r, amt in resources.items())
                self.log(f"  {player.name} gets {res_str}")

    def _handle_seven(self):
        # Players with >7 cards must discard
        self.discard_queue = []
        for p in self.players:
            if p.must_discard():
                self.discard_queue.append(p.index)

        if self.discard_queue:
            self._start_discard()
        else:
            self.state = 'ROBBER_MOVE'
            self.log("Move the robber!")

    # ==========================================================
    # Discard handling
    # ==========================================================
    def _start_discard(self):
        if not self.discard_queue:
            self.state = 'ROBBER_MOVE'
            self.show_discard_dialog = False
            self.log("Move the robber!")
            return

        pidx = self.discard_queue[0]
        self.discard_player = self.players[pidx]
        self.discard_selections = {r: 0 for r in RESOURCE_TYPES}
        self.show_discard_dialog = True
        self.state = 'ROBBER_DISCARD'

    def _next_discard(self):
        self.discard_queue.pop(0)
        if self.discard_queue:
            self._start_discard()
        else:
            self.show_discard_dialog = False
            self.discard_player = None
            self.state = 'ROBBER_MOVE'
            self.log("Move the robber!")

    def _handle_discard_click(self, pos):
        if not self.discard_player or not self.discard_player.is_human:
            return

        player = self.discard_player
        to_discard = player.discard_count()
        current_total = sum(self.discard_selections.values())

        for res, (minus_rect, plus_rect) in self.discard_rects.items():
            if minus_rect.collidepoint(pos):
                if self.discard_selections[res] > 0:
                    self.discard_selections[res] -= 1
                return
            if plus_rect.collidepoint(pos):
                if (current_total < to_discard and
                        self.discard_selections[res] < player.resources.get(res, 0)):
                    self.discard_selections[res] += 1
                return

        if self.discard_confirm_rect and self.discard_confirm_rect.collidepoint(pos):
            if current_total == to_discard:
                for r, amt in self.discard_selections.items():
                    player.remove_resource(r, amt)
                self.log(f"{player.name} discards {to_discard} cards")
                self._next_discard()

    # ==========================================================
    # Robber
    # ==========================================================
    def _move_robber(self, hex_pos):
        self.board.move_robber(hex_pos)
        player = self.players[self.current_player_idx]
        self.log(f"{player.name} moves robber")

        targets = self.board.get_robber_targets(hex_pos, self.current_player_idx)
        targets = [i for i in targets if self.players[i].total_resources() > 0]

        if targets:
            self._steal_targets = targets
            if len(targets) == 1:
                self._steal_from(targets[0])
            else:
                self.state = 'ROBBER_STEAL'
                # Highlight target buildings
                self.valid_spots = []
                for vid, v in self.board.vertices.items():
                    if v['player'] in targets:
                        for hx in v['hexes']:
                            if hx == hex_pos:
                                self.valid_spots.append(vid)
        else:
            self.state = 'MAIN_PHASE'

    def _steal_from(self, target_idx):
        player = self.players[self.current_player_idx]
        target = self.players[target_idx]
        available = [r for r in RESOURCE_TYPES for _ in range(target.resources.get(r, 0))]
        if available:
            stolen = random.choice(available)
            target.remove_resource(stolen)
            player.add_resource(stolen)
            if player.is_human:
                self.log(f"You stole {stolen} from {target.name}")
            elif target.is_human:
                self.log(f"{player.name} stole {stolen} from you")
            else:
                self.log(f"{player.name} stole from {target.name}")
        self.valid_spots = []
        self.state = 'MAIN_PHASE'

    # ==========================================================
    # Knight / Dev cards
    # ==========================================================
    def _play_knight(self, player):
        player.play_dev_card('knight')
        self.log(f"{player.name} plays Knight")
        self._update_largest_army()
        self.state = 'ROBBER_MOVE'

    def _handle_dev_card_click(self, pos):
        for card, rect in self.dev_card_rects.items():
            if rect.collidepoint(pos):
                self.show_dev_card_dialog = False
                player = self.players[self.current_player_idx]
                self._human_play_dev_card(player, card)
                return

        if self.dev_card_cancel_rect and self.dev_card_cancel_rect.collidepoint(pos):
            self.show_dev_card_dialog = False

    def _human_play_dev_card(self, player, card):
        if card == 'knight':
            self._play_knight(player)
        elif card == 'road_building':
            player.play_dev_card('road_building')
            self.log("You play Road Building - place 2 roads")
            self.state = 'ROAD_BUILDING_1'
            self._update_valid_spots()
        elif card == 'year_of_plenty':
            player.play_dev_card('year_of_plenty')
            self.year_of_plenty_count = 0
            self.resource_select_title = "Year of Plenty: Pick resource 1/2"
            self.resource_select_callback = self._yop_callback
            self.show_resource_select = True
        elif card == 'monopoly':
            player.play_dev_card('monopoly')
            self.resource_select_title = "Monopoly: Choose a resource"
            self.resource_select_callback = self._monopoly_callback
            self.show_resource_select = True

    def _yop_callback(self, resource):
        player = self.players[self.current_player_idx]
        player.add_resource(resource)
        self.year_of_plenty_count += 1
        if self.year_of_plenty_count >= 2:
            self.show_resource_select = False
            self.log(f"You played Year of Plenty")
        else:
            self.resource_select_title = "Year of Plenty: Pick resource 2/2"

    def _monopoly_callback(self, resource):
        player = self.players[self.current_player_idx]
        total = 0
        for p in self.players:
            if p.index != player.index:
                amt = p.resources.get(resource, 0)
                p.remove_resource(resource, amt)
                total += amt
        player.add_resource(resource, total)
        self.show_resource_select = False
        self.log(f"You played Monopoly on {resource} (took {total})")

    def _handle_resource_select_click(self, pos):
        for res, rect in self.resource_select_rects.items():
            if rect.collidepoint(pos):
                if self.resource_select_callback:
                    self.resource_select_callback(res)
                return

    # ==========================================================
    # Trade handling
    # ==========================================================
    def _handle_trade_click(self, pos):
        for res, rect in self.trade_give_rects.items():
            if rect.collidepoint(pos):
                self.trade_give = res
                return

        for res, rect in self.trade_recv_rects.items():
            if rect.collidepoint(pos):
                self.trade_receive = res
                return

        if self.trade_cancel_rect and self.trade_cancel_rect.collidepoint(pos):
            self.show_trade_dialog = False
            return

        if self.trade_exec_rect and self.trade_exec_rect.collidepoint(pos):
            self._execute_trade()

    def _execute_trade(self):
        player = self.players[0]
        ratios = self.board.get_player_port_ratios(0)

        if (self.trade_give and self.trade_receive and
                self.trade_give != self.trade_receive):
            ratio = ratios.get(self.trade_give, 4)
            if player.resources.get(self.trade_give, 0) >= ratio:
                player.remove_resource(self.trade_give, ratio)
                player.add_resource(self.trade_receive)
                self.log(f"You traded {ratio} {self.trade_give} for 1 {self.trade_receive}")
                self.show_trade_dialog = False

    # ==========================================================
    # End turn
    # ==========================================================
    def _end_turn(self):
        player = self.players[self.current_player_idx]
        player.end_turn_cards()
        self.dev_card_played_this_turn = False
        self.dice_roll = None
        self.dice_values = (0, 0)

        self.current_player_idx = (self.current_player_idx + 1) % 4
        next_player = self.players[self.current_player_idx]
        self.state = 'PRE_ROLL'
        self.valid_spots = []
        self.log(f"{next_player.name}'s turn")

    # ==========================================================
    # Longest road / Largest army
    # ==========================================================
    def _update_longest_road(self):
        for p in self.players:
            length = self.board.calculate_longest_road(p.index)
            if length >= 5:
                if length > self.longest_road_length:
                    # Take longest road
                    if self.longest_road_owner is not None:
                        self.players[self.longest_road_owner].has_longest_road = False
                    p.has_longest_road = True
                    self.longest_road_owner = p.index
                    self.longest_road_length = length
                    self.log(f"{p.name} takes Longest Road ({length})!")
            # Handle tie-breaking: current holder keeps it

    def _update_largest_army(self):
        for p in self.players:
            if p.played_knights >= 3:
                if p.played_knights > self.largest_army_count:
                    if self.largest_army_owner is not None:
                        self.players[self.largest_army_owner].has_largest_army = False
                    p.has_largest_army = True
                    self.largest_army_owner = p.index
                    self.largest_army_count = p.played_knights
                    self.log(f"{p.name} takes Largest Army ({p.played_knights} knights)!")

    # ==========================================================
    # Victory check
    # ==========================================================
    def _check_victory(self):
        player = self.players[self.current_player_idx]
        if player.calculate_total_vp() >= 10:
            self.winner = player
            self.state = 'GAME_OVER'
            self.log(f"{player.name} WINS with {player.calculate_total_vp()} VP!")
            return True
        return False

    # ==========================================================
    # Valid spots update
    # ==========================================================
    def _update_valid_spots(self):
        player = self.players[self.current_player_idx]
        self.valid_spots = []

        if self.state == 'SETUP_SETTLEMENT':
            self.valid_spots = self.board.get_valid_settlement_spots(
                player.index, initial_placement=True)

        elif self.state == 'SETUP_ROAD':
            self.valid_spots = self.board.get_valid_road_spots(
                player.index, from_vertex=self.last_settlement_vid)

        elif self.state == 'PLACING_SETTLEMENT':
            self.valid_spots = self.board.get_valid_settlement_spots(player.index)

        elif self.state == 'PLACING_CITY':
            self.valid_spots = self.board.get_valid_city_spots(player.index)

        elif self.state in ('PLACING_ROAD', 'ROAD_BUILDING_1', 'ROAD_BUILDING_2'):
            self.valid_spots = self.board.get_valid_road_spots(player.index)


# ==============================================================
# Main entry point
# ==============================================================
def main():
    pygame.init()
    renderer = UIRenderer()
    game = Game()
    clock = pygame.time.Clock()
    running = True

    while running:
        dt = clock.tick(60)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # Check UI buttons first
                btn_action = renderer.get_button_click(event.pos)
                if btn_action:
                    game.handle_button(btn_action)
                else:
                    game.handle_click(event.pos)
            elif event.type == pygame.MOUSEMOTION:
                renderer.handle_hover(event.pos)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if game.show_trade_dialog:
                        game.show_trade_dialog = False
                    elif game.show_dev_card_dialog:
                        game.show_dev_card_dialog = False
                    elif game.show_resource_select:
                        game.show_resource_select = False
                    elif game.state in ('PLACING_ROAD', 'PLACING_SETTLEMENT',
                                        'PLACING_CITY'):
                        game.state = 'MAIN_PHASE'
                        game.valid_spots = []

        game.update(dt)
        renderer.draw(game)

    pygame.quit()
    sys.exit()


if __name__ == '__main__':
    main()
