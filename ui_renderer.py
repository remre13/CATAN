"""
ui_renderer.py - Pygame rendering for Catan
All visual assets drawn programmatically. No external image files.
"""
import math
import pygame
from board import (
    RESOURCE_TYPES, RESOURCE_COLORS, NUMBER_DOTS,
    TERRAIN_INFO, PLAYER_COLORS, BUILDING_COSTS
)

# Screen layout constants
SCREEN_W = 1280
SCREEN_H = 720
BOARD_CENTER_X = 410
BOARD_CENTER_Y = 355
DASHBOARD_X = 840
DASHBOARD_W = SCREEN_W - DASHBOARD_X

# Colors
BG_COLOR = (30, 100, 170)          # Ocean blue
PANEL_BG = (40, 44, 52)            # Dark panel
PANEL_BORDER = (70, 76, 86)
TEXT_COLOR = (230, 230, 230)
TEXT_DIM = (160, 160, 160)
BUTTON_COLOR = (60, 65, 75)
BUTTON_HOVER = (80, 85, 95)
BUTTON_ACTIVE = (50, 130, 80)
BUTTON_DISABLED = (45, 48, 55)
HIGHLIGHT_GREEN = (50, 255, 100, 140)
HIGHLIGHT_YELLOW = (255, 255, 50, 140)
ROBBER_COLOR = (30, 30, 30)
TOKEN_BG = (240, 225, 180)
TOKEN_RED = (200, 40, 40)
PORT_BG = (80, 60, 40)
WATER_LIGHT = (60, 130, 200)


class Button:
    def __init__(self, x, y, w, h, text, action=None):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.action = action
        self.enabled = True
        self.hovered = False
        self.visible = True

    def draw(self, surface, font):
        if not self.visible:
            return
        if not self.enabled:
            color = BUTTON_DISABLED
            text_color = (100, 100, 100)
        elif self.hovered:
            color = BUTTON_HOVER
            text_color = TEXT_COLOR
        else:
            color = BUTTON_COLOR
            text_color = TEXT_COLOR

        pygame.draw.rect(surface, color, self.rect, border_radius=5)
        pygame.draw.rect(surface, PANEL_BORDER, self.rect, 1, border_radius=5)
        txt = font.render(self.text, True, text_color)
        tx = self.rect.centerx - txt.get_width() // 2
        ty = self.rect.centery - txt.get_height() // 2
        surface.blit(txt, (tx, ty))

    def check_hover(self, pos):
        self.hovered = self.rect.collidepoint(pos) and self.enabled

    def check_click(self, pos):
        return self.rect.collidepoint(pos) and self.enabled and self.visible


class UIRenderer:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("Catan Simulator")

        self.font_large = pygame.font.SysFont('Arial', 22, bold=True)
        self.font_medium = pygame.font.SysFont('Arial', 16)
        self.font_small = pygame.font.SysFont('Arial', 13)
        self.font_number = pygame.font.SysFont('Arial', 20, bold=True)
        self.font_title = pygame.font.SysFont('Arial', 28, bold=True)
        self.font_tiny = pygame.font.SysFont('Arial', 11)

        # Buttons
        self.buttons = {}
        self._create_buttons()

        # Overlay surfaces
        self.highlight_surf = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)

    def _create_buttons(self):
        bx = DASHBOARD_X + 15
        bw = DASHBOARD_W - 30
        bh = 30
        by = 420
        gap = 36

        self.buttons['roll_dice'] = Button(bx, by, bw, bh, "Roll Dice", 'roll_dice')
        self.buttons['build_road'] = Button(bx, by + gap, bw // 2 - 3, bh, "Road", 'build_road')
        self.buttons['build_settlement'] = Button(bx + bw // 2 + 3, by + gap, bw // 2 - 3, bh, "Settlement", 'build_settlement')
        self.buttons['build_city'] = Button(bx, by + gap * 2, bw // 2 - 3, bh, "City", 'build_city')
        self.buttons['buy_dev_card'] = Button(bx + bw // 2 + 3, by + gap * 2, bw // 2 - 3, bh, "Dev Card", 'buy_dev_card')
        self.buttons['play_dev_card'] = Button(bx, by + gap * 3, bw // 2 - 3, bh, "Play Card", 'play_dev_card')
        self.buttons['trade'] = Button(bx + bw // 2 + 3, by + gap * 3, bw // 2 - 3, bh, "Bank Trade", 'trade')
        self.buttons['end_turn'] = Button(bx, by + gap * 4, bw, bh, "End Turn", 'end_turn')
        self.buttons['cancel'] = Button(bx, by + gap * 5, bw, bh, "Cancel", 'cancel')

    # ==========================================================
    # Main draw
    # ==========================================================
    def draw(self, game):
        self.screen.fill(BG_COLOR)
        self._draw_water_bg()
        self._draw_board(game.board)
        self._draw_buildings(game.board)
        self._draw_robber(game.board)
        self._draw_ports(game.board)
        self._draw_highlights(game)
        self._draw_dashboard(game)
        self._draw_buttons(game)
        self._draw_game_log(game)
        self._draw_state_info(game)

        if game.show_trade_dialog:
            self._draw_trade_dialog(game)
        if game.show_discard_dialog:
            self._draw_discard_dialog(game)
        if game.show_dev_card_dialog:
            self._draw_dev_card_dialog(game)
        if game.show_resource_select:
            self._draw_resource_select(game)

        pygame.display.flip()

    # ==========================================================
    # Board drawing
    # ==========================================================
    def _draw_water_bg(self):
        # Draw subtle wave pattern in background
        cx, cy = BOARD_CENTER_X, BOARD_CENTER_Y
        for r in range(280, 100, -20):
            alpha = max(10, 50 - r // 8)
            color = (40 + alpha, 110 + alpha // 2, 180 + alpha // 3)
            pygame.draw.circle(self.screen, color, (cx, cy), r, 2)

    def _draw_board(self, board):
        for (q, r), ht in board.hexes.items():
            self._draw_hex(board, ht)
            if ht.number is not None:
                self._draw_number_token(board, ht)

    def _draw_hex(self, board, ht):
        corners = board.hex_corners(ht.q, ht.r)
        screen_corners = [(x + BOARD_CENTER_X, y + BOARD_CENTER_Y) for x, y in corners]

        # Fill
        pygame.draw.polygon(self.screen, ht.color, screen_corners)
        # Border
        pygame.draw.polygon(self.screen, (0, 0, 0), screen_corners, 2)

        # Draw terrain icon in center
        cx, cy = board.hex_center(ht.q, ht.r)
        cx += BOARD_CENTER_X
        cy += BOARD_CENTER_Y
        self._draw_terrain_icon(cx, cy - 5, ht.terrain)

    def _draw_terrain_icon(self, cx, cy, terrain):
        """Draw a small procedural icon for the terrain type."""
        if terrain == 'hills':
            # Small brick pattern
            pygame.draw.rect(self.screen, (150, 70, 40), (cx - 10, cy - 3, 8, 5))
            pygame.draw.rect(self.screen, (160, 80, 50), (cx + 2, cy - 3, 8, 5))
            pygame.draw.rect(self.screen, (140, 65, 35), (cx - 6, cy + 3, 8, 5))
        elif terrain == 'forest':
            # Small tree
            pts = [(cx, cy - 10), (cx - 7, cy + 2), (cx + 7, cy + 2)]
            pygame.draw.polygon(self.screen, (20, 80, 20), pts)
            pygame.draw.rect(self.screen, (100, 60, 30), (cx - 2, cy + 2, 4, 5))
        elif terrain == 'mountains':
            # Mountain peak
            pts = [(cx, cy - 10), (cx - 10, cy + 5), (cx + 10, cy + 5)]
            pygame.draw.polygon(self.screen, (100, 100, 110), pts)
            pts2 = [(cx, cy - 10), (cx - 3, cy - 4), (cx + 3, cy - 4)]
            pygame.draw.polygon(self.screen, (230, 230, 240), pts2)
        elif terrain == 'fields':
            # Wheat stalk
            for dx in [-4, 0, 4]:
                pygame.draw.line(self.screen, (180, 140, 20), (cx + dx, cy + 6), (cx + dx, cy - 4), 2)
                pygame.draw.ellipse(self.screen, (200, 160, 30), (cx + dx - 2, cy - 8, 5, 6))
        elif terrain == 'pasture':
            # Sheep-like blob
            pygame.draw.ellipse(self.screen, (240, 240, 240), (cx - 8, cy - 5, 16, 10))
            pygame.draw.circle(self.screen, (240, 240, 240), (cx - 7, cy - 3), 4)
            pygame.draw.circle(self.screen, (20, 20, 20), (cx - 8, cy - 4), 1)
        elif terrain == 'desert':
            # Cactus
            pygame.draw.rect(self.screen, (60, 140, 60), (cx - 2, cy - 8, 4, 14))
            pygame.draw.rect(self.screen, (60, 140, 60), (cx - 7, cy - 4, 5, 3))
            pygame.draw.rect(self.screen, (60, 140, 60), (cx + 2, cy - 2, 5, 3))

    def _draw_number_token(self, board, ht):
        cx, cy = board.hex_center(ht.q, ht.r)
        cx += BOARD_CENTER_X
        cy += BOARD_CENTER_Y + 14

        # Circle background
        pygame.draw.circle(self.screen, TOKEN_BG, (int(cx), int(cy)), 14)
        pygame.draw.circle(self.screen, (0, 0, 0), (int(cx), int(cy)), 14, 1)

        # Number
        color = TOKEN_RED if ht.number in (6, 8) else (0, 0, 0)
        txt = self.font_number.render(str(ht.number), True, color)
        self.screen.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2 - 1))

        # Dots
        dots = NUMBER_DOTS.get(ht.number, 0)
        dot_y = cy + 10
        start_x = cx - (dots - 1) * 3
        for d in range(dots):
            pygame.draw.circle(self.screen, color, (int(start_x + d * 6), int(dot_y)), 2)

    # ==========================================================
    # Buildings
    # ==========================================================
    def _draw_buildings(self, board):
        # Draw roads
        for ek, edge in board.edges.items():
            if edge['building'] == 'road':
                v1, v2 = ek
                x1, y1 = board.vertices[v1]['pos']
                x2, y2 = board.vertices[v2]['pos']
                color = PLAYER_COLORS[edge['player']]
                p1 = (int(x1 + BOARD_CENTER_X), int(y1 + BOARD_CENTER_Y))
                p2 = (int(x2 + BOARD_CENTER_X), int(y2 + BOARD_CENTER_Y))
                pygame.draw.line(self.screen, (0, 0, 0), p1, p2, 8)
                pygame.draw.line(self.screen, color, p1, p2, 5)

        # Draw settlements and cities
        for vid, v in board.vertices.items():
            if v['building'] is None:
                continue
            sx = int(v['pos'][0] + BOARD_CENTER_X)
            sy = int(v['pos'][1] + BOARD_CENTER_Y)
            color = PLAYER_COLORS[v['player']]

            if v['building'] == 'settlement':
                self._draw_settlement(sx, sy, color)
            elif v['building'] == 'city':
                self._draw_city(sx, sy, color)

    def _draw_settlement(self, x, y, color):
        """Draw a house shape."""
        # House body
        pts = [
            (x - 7, y + 7), (x + 7, y + 7),
            (x + 7, y - 2), (x, y - 9), (x - 7, y - 2)
        ]
        pygame.draw.polygon(self.screen, color, pts)
        pygame.draw.polygon(self.screen, (0, 0, 0), pts, 2)

    def _draw_city(self, x, y, color):
        """Draw a larger church/building shape."""
        # Main building
        pts = [
            (x - 9, y + 8), (x + 9, y + 8),
            (x + 9, y - 3), (x + 4, y - 3),
            (x + 4, y - 8), (x, y - 13),
            (x - 4, y - 8), (x - 4, y - 3),
            (x - 9, y - 3)
        ]
        pygame.draw.polygon(self.screen, color, pts)
        pygame.draw.polygon(self.screen, (0, 0, 0), pts, 2)

    # ==========================================================
    # Robber
    # ==========================================================
    def _draw_robber(self, board):
        if board.robber_hex is None:
            return
        q, r = board.robber_hex
        cx, cy = board.hex_center(q, r)
        cx += BOARD_CENTER_X
        cy += BOARD_CENTER_Y

        # Draw robber figure
        pygame.draw.circle(self.screen, ROBBER_COLOR, (int(cx), int(cy) - 18), 7)
        pygame.draw.rect(self.screen, ROBBER_COLOR, (int(cx) - 5, int(cy) - 12, 10, 16))
        pygame.draw.polygon(self.screen, ROBBER_COLOR, [
            (cx - 8, cy + 4), (cx + 8, cy + 4), (cx + 5, cy - 11), (cx - 5, cy - 11)
        ])

    # ==========================================================
    # Ports
    # ==========================================================
    def _draw_ports(self, board):
        for edge, port_type in board.port_edges:
            v1, v2 = edge
            x1, y1 = board.vertices[v1]['pos']
            x2, y2 = board.vertices[v2]['pos']
            mx = (x1 + x2) / 2 + BOARD_CENTER_X
            my = (y1 + y2) / 2 + BOARD_CENTER_Y

            # Direction away from center
            cx, cy = BOARD_CENTER_X, BOARD_CENTER_Y
            dx = mx - cx
            dy = my - cy
            dist = max(1, math.hypot(dx, dy))
            dx, dy = dx / dist, dy / dist

            px = mx + dx * 18
            py = my + dy * 18

            # Draw port marker
            pygame.draw.circle(self.screen, PORT_BG, (int(px), int(py)), 14)
            pygame.draw.circle(self.screen, (180, 160, 120), (int(px), int(py)), 14, 2)

            # Lines to vertices
            for vx, vy in [(x1, y1), (x2, y2)]:
                svx = int(vx + BOARD_CENTER_X)
                svy = int(vy + BOARD_CENTER_Y)
                pygame.draw.line(self.screen, (180, 160, 120), (int(px), int(py)), (svx, svy), 1)

            # Port text
            if port_type == '3:1':
                txt = self.font_tiny.render("3:1", True, (240, 220, 180))
            else:
                txt = self.font_tiny.render("2:1", True, RESOURCE_COLORS.get(port_type, TEXT_COLOR))
            self.screen.blit(txt, (px - txt.get_width() // 2, py - txt.get_height() // 2))

    # ==========================================================
    # Highlights
    # ==========================================================
    def _draw_highlights(self, game):
        if not game.valid_spots:
            return

        for item in game.valid_spots:
            if isinstance(item, int):
                # Vertex highlight
                v = game.board.vertices[item]
                sx = int(v['pos'][0] + BOARD_CENTER_X)
                sy = int(v['pos'][1] + BOARD_CENTER_Y)
                s = pygame.Surface((24, 24), pygame.SRCALPHA)
                pygame.draw.circle(s, (50, 255, 100, 150), (12, 12), 12)
                self.screen.blit(s, (sx - 12, sy - 12))
            elif isinstance(item, tuple) and len(item) == 2:
                # Edge highlight
                v1, v2 = item
                x1, y1 = game.board.vertices[v1]['pos']
                x2, y2 = game.board.vertices[v2]['pos']
                mx = int((x1 + x2) / 2 + BOARD_CENTER_X)
                my = int((y1 + y2) / 2 + BOARD_CENTER_Y)
                s = pygame.Surface((20, 20), pygame.SRCALPHA)
                pygame.draw.circle(s, (50, 255, 100, 150), (10, 10), 10)
                self.screen.blit(s, (mx - 10, my - 10))

    # ==========================================================
    # Dashboard
    # ==========================================================
    def _draw_dashboard(self, game):
        # Panel background
        panel_rect = pygame.Rect(DASHBOARD_X - 5, 0, DASHBOARD_W + 5, SCREEN_H)
        pygame.draw.rect(self.screen, PANEL_BG, panel_rect)
        pygame.draw.line(self.screen, PANEL_BORDER, (DASHBOARD_X - 5, 0), (DASHBOARD_X - 5, SCREEN_H), 2)

        player = game.players[game.current_player_idx]
        y = 10

        # Current turn indicator
        txt = self.font_large.render(f"Turn: {player.name}", True, player.color)
        self.screen.blit(txt, (DASHBOARD_X + 10, y))
        y += 30

        # Dice display
        if game.dice_roll:
            d1, d2 = game.dice_values
            self._draw_dice(DASHBOARD_X + 40, y + 5, d1)
            self._draw_dice(DASHBOARD_X + 90, y + 5, d2)
            total_txt = self.font_large.render(f"= {game.dice_roll}", True, TEXT_COLOR)
            self.screen.blit(total_txt, (DASHBOARD_X + 140, y + 10))
        else:
            txt = self.font_medium.render("Dice: --", True, TEXT_DIM)
            self.screen.blit(txt, (DASHBOARD_X + 10, y + 10))
        y += 50

        # Separator
        pygame.draw.line(self.screen, PANEL_BORDER, (DASHBOARD_X + 5, y), (SCREEN_W - 10, y))
        y += 8

        # Human player resources
        human = game.players[0]
        txt = self.font_medium.render("Your Resources:", True, TEXT_COLOR)
        self.screen.blit(txt, (DASHBOARD_X + 10, y))
        y += 22
        for res in RESOURCE_TYPES:
            amt = human.resources.get(res, 0)
            rc = RESOURCE_COLORS[res]
            # Color swatch
            pygame.draw.rect(self.screen, rc, (DASHBOARD_X + 15, y + 1, 14, 14))
            pygame.draw.rect(self.screen, (0, 0, 0), (DASHBOARD_X + 15, y + 1, 14, 14), 1)
            name = res.capitalize()
            txt = self.font_medium.render(f"{name}: {amt}", True, TEXT_COLOR)
            self.screen.blit(txt, (DASHBOARD_X + 35, y))
            y += 18
        y += 5

        # Dev cards
        dev_count = len(human.dev_cards)
        txt = self.font_medium.render(f"Dev Cards: {dev_count}", True, TEXT_COLOR)
        self.screen.blit(txt, (DASHBOARD_X + 10, y))
        y += 18
        if human.dev_cards:
            card_counts = {}
            for c in human.dev_cards:
                card_counts[c] = card_counts.get(c, 0) + 1
            for card, cnt in card_counts.items():
                name = card.replace('_', ' ').title()
                txt = self.font_small.render(f"  {name}: {cnt}", True, TEXT_DIM)
                self.screen.blit(txt, (DASHBOARD_X + 10, y))
                y += 15
        y += 5

        # Separator
        pygame.draw.line(self.screen, PANEL_BORDER, (DASHBOARD_X + 5, y), (SCREEN_W - 10, y))
        y += 8

        # All players VP
        txt = self.font_medium.render("Scoreboard:", True, TEXT_COLOR)
        self.screen.blit(txt, (DASHBOARD_X + 10, y))
        y += 22
        for p in game.players:
            vp = p.calculate_public_vp()
            extras = []
            if p.has_longest_road:
                extras.append("LR")
            if p.has_largest_army:
                extras.append("LA")
            extra_str = f" [{','.join(extras)}]" if extras else ""
            info = f"{p.name}: {vp} VP  K:{p.played_knights}{extra_str}"
            txt = self.font_small.render(info, True, p.color)
            self.screen.blit(txt, (DASHBOARD_X + 15, y))
            y += 16

        # Show hidden VP for human
        hidden_vp = human.count_dev_card('victory_point')
        if hidden_vp > 0:
            total = human.calculate_total_vp()
            txt = self.font_small.render(f"(Your total with VP cards: {total})", True, (180, 180, 100))
            self.screen.blit(txt, (DASHBOARD_X + 15, y))
        y += 20

    def _draw_dice(self, x, y, value):
        """Draw a single die."""
        pygame.draw.rect(self.screen, (250, 245, 230), (x, y, 36, 36), border_radius=5)
        pygame.draw.rect(self.screen, (0, 0, 0), (x, y, 36, 36), 2, border_radius=5)

        # Dot positions for each value
        cx, cy = x + 18, y + 18
        dot_positions = {
            1: [(0, 0)],
            2: [(-8, -8), (8, 8)],
            3: [(-8, -8), (0, 0), (8, 8)],
            4: [(-8, -8), (8, -8), (-8, 8), (8, 8)],
            5: [(-8, -8), (8, -8), (0, 0), (-8, 8), (8, 8)],
            6: [(-8, -8), (8, -8), (-8, 0), (8, 0), (-8, 8), (8, 8)],
        }
        for dx, dy in dot_positions.get(value, []):
            pygame.draw.circle(self.screen, (20, 20, 20), (cx + dx, cy + dy), 3)

    # ==========================================================
    # Buttons
    # ==========================================================
    def _draw_buttons(self, game):
        state = game.state
        player = game.players[game.current_player_idx]
        is_human = player.is_human

        # Show/hide and enable/disable based on state
        for b in self.buttons.values():
            b.visible = is_human
            b.enabled = False

        if not is_human:
            return

        if state == 'PRE_ROLL':
            self.buttons['roll_dice'].enabled = True
            if player.can_play_dev_card('knight'):
                self.buttons['play_dev_card'].enabled = True

        elif state == 'MAIN_PHASE':
            self.buttons['end_turn'].enabled = True
            self.buttons['build_road'].enabled = (
                player.can_afford('road') and player.has_pieces('road') and
                bool(game.board.get_valid_road_spots(player.index)))
            self.buttons['build_settlement'].enabled = (
                player.can_afford('settlement') and player.has_pieces('settlement') and
                bool(game.board.get_valid_settlement_spots(player.index)))
            self.buttons['build_city'].enabled = (
                player.can_afford('city') and player.has_pieces('city') and
                bool(game.board.get_valid_city_spots(player.index)))
            self.buttons['buy_dev_card'].enabled = (
                player.can_afford('dev_card') and bool(game.board.dev_card_deck))
            self.buttons['trade'].enabled = True
            if player.can_play_dev_card():
                self.buttons['play_dev_card'].enabled = True

        elif state in ('PLACING_ROAD', 'PLACING_SETTLEMENT', 'PLACING_CITY',
                        'ROBBER_MOVE', 'ROAD_BUILDING_1', 'ROAD_BUILDING_2'):
            self.buttons['cancel'].enabled = True
            self.buttons['cancel'].visible = True

        for b in self.buttons.values():
            b.draw(self.screen, self.font_medium)

    # ==========================================================
    # Game log
    # ==========================================================
    def _draw_game_log(self, game):
        log_y = 590
        log_h = SCREEN_H - log_y - 5
        log_rect = pygame.Rect(DASHBOARD_X, log_y, DASHBOARD_W, log_h)
        pygame.draw.rect(self.screen, (30, 33, 40), log_rect)
        pygame.draw.rect(self.screen, PANEL_BORDER, log_rect, 1)

        # Title
        txt = self.font_small.render("Game Log", True, TEXT_DIM)
        self.screen.blit(txt, (DASHBOARD_X + 5, log_y + 2))

        # Show last N messages
        y = log_y + 18
        max_lines = (log_h - 20) // 14
        messages = game.game_log[-max_lines:]
        for msg in messages:
            txt = self.font_small.render(msg, True, TEXT_DIM)
            self.screen.blit(txt, (DASHBOARD_X + 5, y))
            y += 14

    # ==========================================================
    # State info
    # ==========================================================
    def _draw_state_info(self, game):
        """Draw current state hint at top of board area."""
        hint = self._get_state_hint(game)
        if hint:
            txt = self.font_medium.render(hint, True, (255, 255, 200))
            bg = pygame.Surface((txt.get_width() + 20, txt.get_height() + 8), pygame.SRCALPHA)
            bg.fill((0, 0, 0, 160))
            self.screen.blit(bg, (BOARD_CENTER_X - txt.get_width() // 2 - 10, 5))
            self.screen.blit(txt, (BOARD_CENTER_X - txt.get_width() // 2, 9))

    def _get_state_hint(self, game):
        state = game.state
        p = game.players[game.current_player_idx]
        if state == 'SETUP_SETTLEMENT':
            return f"{p.name}: Place a settlement"
        elif state == 'SETUP_ROAD':
            return f"{p.name}: Place a road"
        elif state == 'PRE_ROLL':
            return "Roll the dice (or play a Knight)"
        elif state == 'ROBBER_DISCARD':
            return "Players with >7 cards must discard half"
        elif state == 'ROBBER_MOVE':
            return f"{p.name}: Move the robber to a new hex"
        elif state == 'ROBBER_STEAL':
            return f"{p.name}: Choose a player to steal from"
        elif state == 'MAIN_PHASE':
            return "Build, Trade, or End Turn"
        elif state == 'PLACING_ROAD':
            return "Click an edge to place a road"
        elif state == 'PLACING_SETTLEMENT':
            return "Click an intersection to place a settlement"
        elif state == 'PLACING_CITY':
            return "Click a settlement to upgrade to city"
        elif state == 'ROAD_BUILDING_1':
            return "Road Building: Place first road"
        elif state == 'ROAD_BUILDING_2':
            return "Road Building: Place second road"
        elif state == 'GAME_OVER':
            winner = game.winner
            if winner:
                return f"{winner.name} wins with {winner.calculate_total_vp()} VP!"
        return None

    # ==========================================================
    # Trade dialog
    # ==========================================================
    def _draw_trade_dialog(self, game):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        self.screen.blit(overlay, (0, 0))

        dw, dh = 500, 360
        dx = (SCREEN_W - dw) // 2
        dy = (SCREEN_H - dh) // 2
        pygame.draw.rect(self.screen, PANEL_BG, (dx, dy, dw, dh), border_radius=8)
        pygame.draw.rect(self.screen, PANEL_BORDER, (dx, dy, dw, dh), 2, border_radius=8)

        txt = self.font_large.render("Bank Trade", True, TEXT_COLOR)
        self.screen.blit(txt, (dx + dw // 2 - txt.get_width() // 2, dy + 10))

        player = game.players[0]
        ratios = game.board.get_player_port_ratios(0)

        y = dy + 45
        txt = self.font_medium.render("Click a resource to GIVE:", True, TEXT_COLOR)
        self.screen.blit(txt, (dx + 15, y))
        y += 25

        game.trade_give_rects = {}
        for i, res in enumerate(RESOURCE_TYPES):
            ratio = ratios[res]
            amt = player.resources.get(res, 0)
            rx = dx + 15 + i * 95
            ry = y
            rect = pygame.Rect(rx, ry, 88, 55)
            game.trade_give_rects[res] = rect

            bg = (70, 75, 85) if game.trade_give == res else (50, 55, 65)
            pygame.draw.rect(self.screen, bg, rect, border_radius=4)
            if amt >= ratio:
                pygame.draw.rect(self.screen, (80, 180, 80), rect, 2, border_radius=4)
            else:
                pygame.draw.rect(self.screen, (80, 80, 80), rect, 1, border_radius=4)

            # Resource color dot
            pygame.draw.circle(self.screen, RESOURCE_COLORS[res], (rx + 44, ry + 15), 8)
            t = self.font_small.render(f"{res[:3].upper()} x{amt}", True, TEXT_COLOR)
            self.screen.blit(t, (rx + 44 - t.get_width() // 2, ry + 28))
            t = self.font_tiny.render(f"({ratio}:1)", True, TEXT_DIM)
            self.screen.blit(t, (rx + 44 - t.get_width() // 2, ry + 42))

        y += 65
        txt = self.font_medium.render("Click a resource to RECEIVE:", True, TEXT_COLOR)
        self.screen.blit(txt, (dx + 15, y))
        y += 25

        game.trade_recv_rects = {}
        for i, res in enumerate(RESOURCE_TYPES):
            rx = dx + 15 + i * 95
            ry = y
            rect = pygame.Rect(rx, ry, 88, 45)
            game.trade_recv_rects[res] = rect

            bg = (70, 75, 85) if game.trade_receive == res else (50, 55, 65)
            pygame.draw.rect(self.screen, bg, rect, border_radius=4)
            pygame.draw.rect(self.screen, (100, 100, 100), rect, 1, border_radius=4)

            pygame.draw.circle(self.screen, RESOURCE_COLORS[res], (rx + 44, ry + 12), 8)
            t = self.font_small.render(res[:3].upper(), True, TEXT_COLOR)
            self.screen.blit(t, (rx + 44 - t.get_width() // 2, ry + 25))

        y += 55

        # Execute and Cancel buttons
        exec_rect = pygame.Rect(dx + 50, y + 15, 180, 35)
        cancel_rect = pygame.Rect(dx + 270, y + 15, 180, 35)
        game.trade_exec_rect = exec_rect
        game.trade_cancel_rect = cancel_rect

        can_execute = (game.trade_give and game.trade_receive and
                       game.trade_give != game.trade_receive and
                       player.resources.get(game.trade_give, 0) >= ratios.get(game.trade_give, 4))

        exec_color = BUTTON_ACTIVE if can_execute else BUTTON_DISABLED
        pygame.draw.rect(self.screen, exec_color, exec_rect, border_radius=5)
        txt = self.font_medium.render("Execute Trade", True, TEXT_COLOR)
        self.screen.blit(txt, (exec_rect.centerx - txt.get_width() // 2,
                               exec_rect.centery - txt.get_height() // 2))

        pygame.draw.rect(self.screen, BUTTON_COLOR, cancel_rect, border_radius=5)
        txt = self.font_medium.render("Cancel", True, TEXT_COLOR)
        self.screen.blit(txt, (cancel_rect.centerx - txt.get_width() // 2,
                               cancel_rect.centery - txt.get_height() // 2))

    # ==========================================================
    # Discard dialog
    # ==========================================================
    def _draw_discard_dialog(self, game):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        self.screen.blit(overlay, (0, 0))

        player = game.discard_player
        if player is None:
            return
        to_discard = player.discard_count()

        dw, dh = 460, 300
        dx = (SCREEN_W - dw) // 2
        dy = (SCREEN_H - dh) // 2
        pygame.draw.rect(self.screen, PANEL_BG, (dx, dy, dw, dh), border_radius=8)
        pygame.draw.rect(self.screen, PANEL_BORDER, (dx, dy, dw, dh), 2, border_radius=8)

        txt = self.font_large.render(f"{player.name}: Discard {to_discard} cards", True, TEXT_COLOR)
        self.screen.blit(txt, (dx + dw // 2 - txt.get_width() // 2, dy + 10))

        current_total = sum(game.discard_selections.values())
        y = dy + 45

        game.discard_rects = {}
        for i, res in enumerate(RESOURCE_TYPES):
            amt = player.resources.get(res, 0)
            selected = game.discard_selections.get(res, 0)
            ry = y + i * 38

            pygame.draw.circle(self.screen, RESOURCE_COLORS[res], (dx + 30, ry + 12), 8)
            txt = self.font_medium.render(f"{res.capitalize()}: {amt}", True, TEXT_COLOR)
            self.screen.blit(txt, (dx + 45, ry + 3))

            # - button
            minus_rect = pygame.Rect(dx + 220, ry, 30, 26)
            pygame.draw.rect(self.screen, BUTTON_COLOR, minus_rect, border_radius=3)
            t = self.font_medium.render("-", True, TEXT_COLOR)
            self.screen.blit(t, (minus_rect.centerx - t.get_width() // 2, minus_rect.centery - t.get_height() // 2))

            # Count
            t = self.font_large.render(str(selected), True, (255, 200, 50))
            self.screen.blit(t, (dx + 270 - t.get_width() // 2, ry + 1))

            # + button
            plus_rect = pygame.Rect(dx + 300, ry, 30, 26)
            pygame.draw.rect(self.screen, BUTTON_COLOR, plus_rect, border_radius=3)
            t = self.font_medium.render("+", True, TEXT_COLOR)
            self.screen.blit(t, (plus_rect.centerx - t.get_width() // 2, plus_rect.centery - t.get_height() // 2))

            game.discard_rects[res] = (minus_rect, plus_rect)

        # Confirm button
        confirm_rect = pygame.Rect(dx + dw // 2 - 80, dy + dh - 50, 160, 35)
        game.discard_confirm_rect = confirm_rect
        can_confirm = (current_total == to_discard)
        color = BUTTON_ACTIVE if can_confirm else BUTTON_DISABLED
        pygame.draw.rect(self.screen, color, confirm_rect, border_radius=5)
        status_text = f"Confirm ({current_total}/{to_discard})"
        txt = self.font_medium.render(status_text, True, TEXT_COLOR)
        self.screen.blit(txt, (confirm_rect.centerx - txt.get_width() // 2,
                               confirm_rect.centery - txt.get_height() // 2))

    # ==========================================================
    # Dev card dialog
    # ==========================================================
    def _draw_dev_card_dialog(self, game):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        self.screen.blit(overlay, (0, 0))

        player = game.players[game.current_player_idx]
        playable = player.get_playable_dev_cards()

        dw, dh = 350, 50 + len(playable) * 50 + 60
        dx = (SCREEN_W - dw) // 2
        dy = (SCREEN_H - dh) // 2
        pygame.draw.rect(self.screen, PANEL_BG, (dx, dy, dw, dh), border_radius=8)
        pygame.draw.rect(self.screen, PANEL_BORDER, (dx, dy, dw, dh), 2, border_radius=8)

        txt = self.font_large.render("Play Development Card", True, TEXT_COLOR)
        self.screen.blit(txt, (dx + dw // 2 - txt.get_width() // 2, dy + 10))

        game.dev_card_rects = {}
        y = dy + 45
        card_colors = {
            'knight': (140, 80, 180),
            'road_building': (80, 160, 80),
            'year_of_plenty': (80, 140, 200),
            'monopoly': (200, 160, 40),
        }
        for card, count in playable.items():
            rect = pygame.Rect(dx + 20, y, dw - 40, 40)
            game.dev_card_rects[card] = rect
            color = card_colors.get(card, BUTTON_COLOR)
            pygame.draw.rect(self.screen, color, rect, border_radius=5)
            name = card.replace('_', ' ').title()
            txt = self.font_medium.render(f"{name} (x{count})", True, TEXT_COLOR)
            self.screen.blit(txt, (rect.centerx - txt.get_width() // 2,
                                   rect.centery - txt.get_height() // 2))
            y += 50

        # Cancel
        cancel_rect = pygame.Rect(dx + dw // 2 - 60, y + 5, 120, 32)
        game.dev_card_cancel_rect = cancel_rect
        pygame.draw.rect(self.screen, BUTTON_COLOR, cancel_rect, border_radius=5)
        txt = self.font_medium.render("Cancel", True, TEXT_COLOR)
        self.screen.blit(txt, (cancel_rect.centerx - txt.get_width() // 2,
                               cancel_rect.centery - txt.get_height() // 2))

    # ==========================================================
    # Resource select (Year of Plenty / Monopoly)
    # ==========================================================
    def _draw_resource_select(self, game):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        self.screen.blit(overlay, (0, 0))

        dw, dh = 450, 140
        dx = (SCREEN_W - dw) // 2
        dy = (SCREEN_H - dh) // 2
        pygame.draw.rect(self.screen, PANEL_BG, (dx, dy, dw, dh), border_radius=8)
        pygame.draw.rect(self.screen, PANEL_BORDER, (dx, dy, dw, dh), 2, border_radius=8)

        title = game.resource_select_title or "Choose a resource"
        txt = self.font_large.render(title, True, TEXT_COLOR)
        self.screen.blit(txt, (dx + dw // 2 - txt.get_width() // 2, dy + 10))

        game.resource_select_rects = {}
        for i, res in enumerate(RESOURCE_TYPES):
            rx = dx + 15 + i * 86
            ry = dy + 50
            rect = pygame.Rect(rx, ry, 78, 60)
            game.resource_select_rects[res] = rect
            pygame.draw.rect(self.screen, (55, 60, 70), rect, border_radius=5)
            pygame.draw.rect(self.screen, RESOURCE_COLORS[res], rect, 2, border_radius=5)
            pygame.draw.circle(self.screen, RESOURCE_COLORS[res], (rx + 39, ry + 20), 12)
            t = self.font_small.render(res.capitalize(), True, TEXT_COLOR)
            self.screen.blit(t, (rx + 39 - t.get_width() // 2, ry + 38))

    # ==========================================================
    # Utility
    # ==========================================================
    def handle_hover(self, pos):
        for b in self.buttons.values():
            b.check_hover(pos)

    def get_button_click(self, pos):
        for name, b in self.buttons.items():
            if b.check_click(pos):
                return b.action
        return None
