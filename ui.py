import textwrap

import pygame
import utils


class UI:
    def __init__(self, font=None, small_font=None):
        self.font = font
        self.small_font = small_font
        self.menus = {}
        self.disabled = set()

    def add(self, element, menu, group=None):
        self.menus.setdefault(menu, [])
        if group is not None:
            element.group = group
        if isinstance(element, Popup):
            self.menus[menu] = [i for i in self.menus[menu] if not isinstance(i, Popup)]
        element.menu = menu
        self.menus[menu].append(element)
        return element

    def elements(self, menu):
        return self.menus.get(menu, [])

    def clear(self, menu, *groups):
        if not groups:
            self.menus[menu] = []
            return
        self.menus[menu] = [e for e in self.elements(menu) if getattr(e, "group", "") not in groups]

    def set_enabled(self, menu, enabled):
        if enabled:
            self.disabled.discard(menu)
        else:
            self.disabled.add(menu)

    def draw(self, *menus):
        for menu in menus:
            if menu in self.disabled: continue
            for element in self.elements(menu):
                element.draw()

    def _top_first(self, menu):
        elements = list(reversed(self.elements(menu)))
        return [e for e in elements if getattr(e, "on_top", False)] + [e for e in elements if not getattr(e, "on_top", False)]

    def click(self, *menus):
        for menu in reversed(menus):
            if menu in self.disabled: continue
            for element in self._top_first(menu):
                if getattr(element, "hover", None) and element.hover():
                    if getattr(element, "click", None):
                        element.click()
                    return

    def hover(self, *menus):
        for menu in reversed(menus):
            if menu in self.disabled: continue
            for element in self._top_first(menu):
                if getattr(element, "hover", None) and element.hover():
                    return element
        return None

    def update_animation(self, dt, *menus):
        for menu in menus:
            if menu in self.disabled: continue
            for element in self.elements(menu):
                element.update_animation(dt)

    def draw_tooltip(self, *menus):
        element = self.hover(*menus)
        if element is None or not element.name:
            return
        screen = pygame.display.get_surface()
        mouse_x, mouse_y = pygame.mouse.get_pos()
        title = self.font.render(element.name, True, (255,) * 3)
        lines = []
        for line in (element.desc or "").splitlines():
            lines.extend(textwrap.wrap(line, width=50) or [""])
        spacing = self.small_font.get_linesize()
        line_w = max([self.small_font.size(l)[0] for l in lines], default=0)
        w = max(title.get_width() + 20, line_w + 20, 150)
        h = max(title.get_height() + len(lines) * spacing + 15, 50)
        mouse_x = min(mouse_x, screen.get_width() - w)
        mouse_y = min(mouse_y, screen.get_height() - h)
        box = pygame.Rect(mouse_x, mouse_y, w, h)
        pygame.draw.rect(screen, (80,) * 3, box)
        pygame.draw.rect(screen, (60,) * 3, box, width=5)
        screen.blit(title, (mouse_x + 10, mouse_y + 5))
        y = mouse_y + title.get_height() + 5
        for i, line in enumerate(lines):
            screen.blit(self.small_font.render(line, True, (255,) * 3), (mouse_x + 10, y + i * spacing))


class ButtonTemplate:
    def __init__(self, x, y, width, height, func, anchor="top-left", enabled=True, anim_start_pos=None, name="", desc="", group=""):
        self.base_x = x
        self.base_y = y
        self.width = width
        self.height = height
        self.func = func
        self.anchor = anchor.lower()
        self.enabled = enabled
        self.name = name
        self.desc = desc
        self.group = group
        self.anim_progress = 0.0
        self.anim_start_pos = anim_start_pos if anim_start_pos else (0, 0)

    @property
    def target_x(self):
        screen = pygame.display.get_surface()
        screen_width = screen.get_width() if screen else 800
        if "right" in self.anchor:
            return screen_width - self.base_x - self.width
        elif "center" in self.anchor:
            return (screen_width // 2) - (self.width // 2) + self.base_x
        return self.base_x

    @property
    def target_y(self):
        screen = pygame.display.get_surface()
        screen_height = screen.get_height() if screen else 600
        if "bottom" in self.anchor:
            return screen_height - self.base_y - self.height
        elif "center" in self.anchor:
            return (screen_height // 2) - (self.height // 2) + self.base_y
        return self.base_y

    @property
    def start_x(self):
        return self.target_x + self.anim_start_pos[0]

    @property
    def start_y(self):
        return self.target_y + self.anim_start_pos[1]

    @property
    def x(self):
        sx = self.start_x
        tx = self.target_x
        return utils.ease_out(sx, tx, self.anim_progress)

    @property
    def y(self):
        sy = self.start_y
        ty = self.target_y
        return utils.ease_out(sy, ty, self.anim_progress)

    def update_animation(self, dt):
        if self.anim_progress < 1.0:
            self.anim_progress = min(1.0, self.anim_progress + dt * 8.0)

    def click(self):
        if not self.enabled:
            return
        self.func(self)

    def hover(self):
        if not self.enabled:
            return False
        mx, my = pygame.mouse.get_pos()
        return self.x <= mx <= self.x + self.width and self.y <= my <= self.y + self.height


class ImageButton(ButtonTemplate):
    def __init__(self, x, y, width, height, image, func, anchor="top-left", enabled=True, anim_start_pos=None, name="", desc="", group=""):
        super().__init__(x, y, width, height, func, anchor, enabled, anim_start_pos, name, desc, group)
        self.image = pygame.transform.scale(image, (int(max(1, width)), int(max(1, height))))
        self.angle = 0

    def draw(self):
        if not self.enabled:
            return

        screen = pygame.display.get_surface()

        surf = pygame.transform.rotate(self.image, self.angle)
        surf.set_alpha(250 if self.hover() else 210)

        rect = surf.get_rect(
            center=(
                int(self.x + self.width / 2),
                int(self.y + self.height / 2)
            )
        )

        screen.blit(surf, rect)


class TextButton(ButtonTemplate):
    def __init__(self, x, y, width, height, text, font, func, anchor="top-left", enabled=True, anim_start_pos=None,
                 text_color=(255, 255, 255), bg_color=(80, 80, 80), hover_bg_color=(100, 100, 100),
                 border_color=(50, 50, 50), name="", desc="", group=""):
        super().__init__(x, y, width, height, func, anchor, enabled, anim_start_pos, name, desc, group)
        self.text = text
        self.font = font
        self.text_color = text_color
        self.bg_color = bg_color
        self.hover_bg_color = hover_bg_color
        self.border_color = border_color

    def draw(self):
        if not self.enabled: return
        screen = pygame.display.get_surface()

        current_bg = self.hover_bg_color if self.hover() else self.bg_color

        rect = pygame.Rect(int(self.x), int(self.y), int(self.width), int(self.height))
        pygame.draw.rect(screen, current_bg, rect)
        pygame.draw.rect(screen, self.border_color, rect, width=2)

        text_surf = self.font.render(self.text, True, self.text_color)
        text_rect = text_surf.get_rect(center=rect.center)
        screen.blit(text_surf, text_rect)


class TextInput(ButtonTemplate):
    """Simple single-line text input. Click to focus, type to edit, Enter to confirm, Escape to cancel."""
    def __init__(self, x, y, width, height, font, initial="", on_confirm=None, on_cancel=None,
                 anchor="top-left", enabled=True, numeric=False, allow_float=False,
                 text_color=(255, 255, 255), bg_color=(40, 40, 40),
                 active_bg=(50, 50, 70), border_color=(100, 100, 100),
                 active_border=(120, 160, 220), name="", desc="", group=""):
        super().__init__(x, y, width, height, lambda b: None, anchor, enabled, None, name, desc, group)
        self.font = font
        self.text = str(initial)
        self.on_confirm = on_confirm
        self.on_cancel = on_cancel
        self.numeric = numeric
        self.allow_float = allow_float
        self.text_color = text_color
        self.bg_color = bg_color
        self.active_bg = active_bg
        self.border_color = border_color
        self.active_border = active_border
        self.active = False
        self.cursor_visible = True
        self.cursor_timer = 0.0
        self._original = self.text

    def activate(self):
        self.active = True
        self._original = self.text
        self.cursor_visible = True
        self.cursor_timer = 0.0

    def deactivate(self, confirm=True):
        if not self.active:
            return
        self.active = False
        if confirm:
            if self.on_confirm:
                self.on_confirm(self.text)
        else:
            self.text = self._original
            if self.on_cancel:
                self.on_cancel()

    def click(self):
        if not self.enabled:
            return
        self.activate()

    def handle_key(self, event):
        """Call this from the main KEYDOWN loop when this input might be active.
        Returns True if the event was consumed."""
        if not self.active or not self.enabled:
            return False

        if event.key == pygame.K_RETURN or event.key == pygame.K_KP_ENTER:
            self.deactivate(confirm=True)
            return True
        if event.key == pygame.K_ESCAPE:
            self.deactivate(confirm=False)
            return True
        if event.key == pygame.K_BACKSPACE:
            self.text = self.text[:-1]
            return True

        char = event.unicode
        if not char:
            return False

        if self.numeric:
            allowed = "0123456789-"
            if self.allow_float:
                allowed += "."
            if char not in allowed:
                return True  # consume but ignore invalid
            # basic validation: only one dot, minus only at start
            if char == '.' and '.' in self.text:
                return True
            if char == '-' and (self.text or self.text.startswith('-')):
                return True

        self.text += char
        return True

    def update_animation(self, dt):
        super().update_animation(dt)
        if self.active:
            self.cursor_timer += dt
            if self.cursor_timer >= 0.5:
                self.cursor_timer = 0.0
                self.cursor_visible = not self.cursor_visible

    def draw(self):
        if not self.enabled:
            return
        screen = pygame.display.get_surface()
        rect = pygame.Rect(int(self.x), int(self.y), int(self.width), int(self.height))

        bg = self.active_bg if self.active else self.bg_color
        border = self.active_border if self.active else self.border_color

        pygame.draw.rect(screen, bg, rect, border_radius=4)
        pygame.draw.rect(screen, border, rect, width=2, border_radius=4)

        display = self.text
        if self.active and self.cursor_visible:
            display += "|"

        text_surf = self.font.render(display if display else " ", True, self.text_color)
        # left-align with a little padding
        text_x = rect.x + 10
        text_y = rect.y + (rect.height - text_surf.get_height()) // 2
        # clip if too long
        max_w = rect.width - 20
        if text_surf.get_width() > max_w:
            # show the end of the string
            while text_surf.get_width() > max_w and len(display) > 1:
                display = display[1:]
                text_surf = self.font.render(display, True, self.text_color)
        screen.blit(text_surf, (text_x, text_y))


class Slider(ButtonTemplate):
    def __init__(self, x, y, width, height, min_val=0, max_val=100, value=None, on_change=None,
                 font=None, label="", step=1, anchor="top-left", enabled=True, anim_start_pos=None,
                 label_width=0, value_width=0,
                 track_color=(40, 40, 40), fill_color=(120, 160, 220), handle_color=(230, 230, 230),
                 handle_hover_color=(255, 255, 255), border_color=(100, 100, 100),
                 text_color=(255, 255, 255), name="", desc="", group=""):
        super().__init__(x, y, width, height, lambda b: None, anchor, enabled, anim_start_pos, name, desc, group)
        self.min_val = min_val
        self.max_val = max_val
        self.step = step
        self.on_change = on_change
        self.font = font
        self.label = label
        self.label_width = label_width
        self.value_width = value_width
        self.track_color = track_color
        self.fill_color = fill_color
        self.handle_color = handle_color
        self.handle_hover_color = handle_hover_color
        self.border_color = border_color
        self.text_color = text_color
        self.dragging = False
        self._was_pressed = False
        self._value = self._clean(min_val if value is None else value)

    def _clean(self, v):
        v = max(self.min_val, min(self.max_val, v))
        if self.step:
            v = self.min_val + round((v - self.min_val) / self.step) * self.step
            v = max(self.min_val, min(self.max_val, v))
        if isinstance(self.step, int) and isinstance(self.min_val, int):
            v = int(round(v))
        return v

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, v):
        self.set_value(v)

    def set_value(self, v, notify=False):
        v = self._clean(v)
        changed = v != self._value
        self._value = v
        if changed and notify and self.on_change:
            self.on_change(v)

    @property
    def fraction(self):
        span = self.max_val - self.min_val
        return 0.0 if span == 0 else (self._value - self.min_val) / span

    def track_rect(self):
        left = self.x + self.label_width
        right = self.x + self.width - self.value_width
        return pygame.Rect(int(left), int(self.y), int(max(1, right - left)), int(self.height))

    def _value_from_mouse(self, mx):
        track = self.track_rect()
        t = (mx - track.left) / track.width
        t = max(0.0, min(1.0, t))
        return self.min_val + t * (self.max_val - self.min_val)

    def click(self):
        pass

    def _update_input(self):
        pressed = pygame.mouse.get_pressed()[0]
        mx, my = pygame.mouse.get_pos()
        if not pressed:
            self.dragging = False
        elif not self._was_pressed and self.hover():
            self.dragging = True
        self._was_pressed = pressed
        if self.dragging:
            self.set_value(self._value_from_mouse(mx), notify=True)

    def draw(self):
        if not self.enabled:
            return
        self._update_input()
        screen = pygame.display.get_surface()
        track = self.track_rect()
        mid_y = track.centery

        bar_height = 16
        bar = pygame.Rect(track.left, mid_y - bar_height/2, track.width, bar_height)
        pygame.draw.rect(screen, self.track_color, bar, border_radius=4)
        fill_w = int(track.width * self.fraction)
        if fill_w > 0:
            pygame.draw.rect(screen, self.fill_color, pygame.Rect(bar.left, bar.top, fill_w, bar.height), border_radius=4)
        pygame.draw.rect(screen, self.border_color, bar, width=1, border_radius=4)

        handle_w = max(8, int(self.height * 0.4))
        handle = pygame.Rect(0, 0, handle_w, int(self.height))
        handle.center = (track.left + fill_w, mid_y)
        handle.clamp_ip(pygame.Rect(track.left - handle_w // 2, track.top, track.width + handle_w, track.height))
        active = self.dragging or self.hover()
        pygame.draw.rect(screen, self.handle_hover_color if active else self.handle_color, handle, border_radius=3)
        pygame.draw.rect(screen, self.border_color, handle, width=2, border_radius=3)

        if self.font is not None:
            if self.label and self.label_width:
                surf = self.font.render(self.label, True, self.text_color)
                screen.blit(surf, (int(self.x), mid_y - surf.get_height() // 2))
            if self.value_width:
                surf = self.font.render(str(self._value), True, self.text_color)
                screen.blit(surf, (int(self.x + self.width - self.value_width + 10), mid_y - surf.get_height() // 2))


class ColorSwatch(ButtonTemplate):
    def __init__(self, x, y, width, height, get_color, anchor="top-left", enabled=True, anim_start_pos=None,
                 border_color=(50, 50, 50), name="", desc="", group=""):
        super().__init__(x, y, width, height, lambda b: None, anchor, enabled, anim_start_pos, name, desc, group)
        self.get_color = get_color
        self.border_color = border_color

    def click(self):
        pass

    def draw(self):
        if not self.enabled:
            return
        screen = pygame.display.get_surface()
        rect = pygame.Rect(int(self.x), int(self.y), int(self.width), int(self.height))
        r, g, b = (max(0, min(255, int(c))) for c in self.get_color()[:3])
        pygame.draw.rect(screen, (r, g, b), rect)
        pygame.draw.rect(screen, self.border_color, rect, width=3)


class Dropdown(ButtonTemplate):
    def __init__(self, x, y, width, height, options, font, value=None, on_change=None,
                 anchor="top-left", enabled=True, anim_start_pos=None, icon_size=None,
                 text_color=(255, 255, 255), bg_color=(40, 40, 40), hover_bg_color=(70, 70, 70),
                 selected_bg_color=(55, 55, 80), border_color=(100, 100, 100), active_border=(100, 100, 100),
                 name="", desc="", group=""):
        super().__init__(x, y, width, height, lambda b: None, anchor, enabled, anim_start_pos, name, desc, group)
        self.font = font
        self.on_change = on_change
        self.names = list(options)
        self.icon_size = int(icon_size or max(1, height - 12))
        self.icons = {n: pygame.transform.scale(i, (self.icon_size, self.icon_size))
                      for n, i in options.items() if i is not None}
        self.value = value if value in options else (self.names[0] if self.names else None)
        self.text_color = text_color
        self.bg_color = bg_color
        self.hover_bg_color = hover_bg_color
        self.selected_bg_color = selected_bg_color
        self.border_color = border_color
        self.active_border = active_border
        self.open = False
        self._was_pressed = False

    @property
    def on_top(self):
        return self.open

    def box_rect(self):
        return pygame.Rect(int(self.x), int(self.y), int(self.width), int(self.height))

    def list_rect(self):
        screen = pygame.display.get_surface()
        sh = screen.get_height() if screen else 600
        h = int(self.height) * len(self.names)
        top = int(self.y + self.height)
        if top + h > sh and self.y - h >= 0:
            top = int(self.y - h)
        return pygame.Rect(int(self.x), top, int(self.width), h)

    def set_value(self, v, notify=False):
        if v not in self.names:
            return
        changed = v != self.value
        self.value = v
        if changed and notify and self.on_change:
            self.on_change(v)

    def hover(self):
        if not self.enabled:
            return False
        mouse = pygame.mouse.get_pos()
        if self.box_rect().collidepoint(mouse):
            return True
        return self.open and self.list_rect().collidepoint(mouse)

    def click(self):
        if not self.enabled:
            return
        mouse = pygame.mouse.get_pos()
        if self.open and self.list_rect().collidepoint(mouse):
            index = (mouse[1] - self.list_rect().top) // int(self.height)
            if 0 <= index < len(self.names):
                self.set_value(self.names[index], notify=True)
            self.open = False
        elif self.box_rect().collidepoint(mouse):
            self.open = not self.open
        else:
            self.open = False

    def _draw_row(self, screen, rect, option, bg=None):
        if bg is not None:
            pygame.draw.rect(screen, bg, rect)
        left = rect.x + 8
        if option in self.icons:
            screen.blit(self.icons[option], (left, rect.y + (rect.height - self.icon_size) // 2))
            left += self.icon_size + 8
        text = self.font.render(str(option), True, self.text_color)
        screen.blit(text, (left, rect.y + (rect.height - text.get_height()) // 2))

    def draw(self):
        if not self.enabled:
            return
        pressed = pygame.mouse.get_pressed()[0]
        if self.open and pressed and not self._was_pressed and not self.hover():
            self.open = False
        self._was_pressed = pressed

        screen = pygame.display.get_surface()
        box = self.box_rect()
        pygame.draw.rect(screen, self.hover_bg_color if self.hover() and not self.open else self.bg_color, box,
                         border_radius=4)
        pygame.draw.rect(screen, self.active_border if self.open else self.border_color, box, width=2,
                         border_radius=4)
        if self.value is not None:
            self._draw_row(screen, box, self.value)
        cx, cy = box.right - 20, box.centery
        points = [(cx - 6, cy + 3), (cx + 6, cy + 3), (cx, cy - 4)] if self.open else \
                 [(cx - 6, cy - 3), (cx + 6, cy - 3), (cx, cy + 4)]
        pygame.draw.polygon(screen, self.text_color, points)

        if self.open:
            lst = self.list_rect()
            pygame.draw.rect(screen, self.bg_color, lst)
            mouse = pygame.mouse.get_pos()
            for i, option in enumerate(self.names):
                row = pygame.Rect(lst.x, lst.y + i * int(self.height), lst.width, int(self.height))
                if row.collidepoint(mouse):
                    bg = self.hover_bg_color
                elif option == self.value:
                    bg = self.selected_bg_color
                else:
                    bg = None
                self._draw_row(screen, row, option, bg)
            pygame.draw.rect(screen, self.active_border, lst, width=2)


class Popup:
    def __init__(self, options, font, x=None, y=None):
        mouse_x, mouse_y = pygame.mouse.get_pos()
        screen = pygame.display.get_surface()
        sw, sh = screen.get_size() if screen else (800, 600)
        self.x = (mouse_x / sw) if x is None else max(0, min(1, x))
        self.y = (mouse_y / sh) if y is None else max(0, min(1, y))
        self.options = options
        self.enabled = True
        self.font = font
        self.option_height = 32
        self.padding = 8
        self.width = max((self.font.size(name)[0] + 36 for name in options), default=0) + self.padding * 2
        self.height = len(options) * self.option_height + self.padding * 2
        self.name = False
        self.group = None

    @property
    def screen_x(self):
        screen = pygame.display.get_surface()
        sw = screen.get_width() if screen else 800
        x = int(self.x * sw)
        if x + self.width > sw:
            x -= self.width
        return max(0, min(sw - self.width, x))

    @property
    def screen_y(self):
        screen = pygame.display.get_surface()
        sh = screen.get_height() if screen else 600
        y = int(self.y * sh)
        if y + self.height > sh:
            y -= self.height
        return max(0, min(sh - self.height, y))

    def update_animation(self, dt):
        pass

    def hover(self):
        if not self.enabled:
            return False
        return pygame.Rect(self.screen_x, self.screen_y, self.width, self.height).collidepoint(pygame.mouse.get_pos())

    def click(self):
        if not self.enabled:
            return
        mouse = pygame.mouse.get_pos()
        for i, (name, (icon, callback)) in enumerate(self.options.items()):
            rect = pygame.Rect(self.screen_x + self.padding, self.screen_y + self.padding + i * self.option_height, self.width - self.padding * 2, self.option_height)
            if rect.collidepoint(mouse):
                self.enabled = False
                callback()
                return
        self.enabled = False

    def draw(self):
        if not self.enabled:
            return
        screen = pygame.display.get_surface()
        x, y = self.screen_x, self.screen_y
        rect = pygame.Rect(x, y, self.width, self.height)
        pygame.draw.rect(screen, (80,) * 3, rect)
        pygame.draw.rect(screen, (70,) * 3, rect, 10)
        mouse = pygame.mouse.get_pos()
        for i, (name, (icon, callback)) in enumerate(self.options.items()):
            oy = y + self.padding + i * self.option_height
            option_rect = pygame.Rect(x + self.padding, oy, self.width - self.padding * 2, self.option_height)
            if option_rect.collidepoint(mouse):
                pygame.draw.rect(screen, (65, 65, 65), option_rect, border_radius=3)
            screen.blit(icon, (x + self.padding + 4, oy + (self.option_height - icon.get_height()) // 2))
            text = self.font.render(name, True, (255, 255, 255))
            screen.blit(text, (x + self.padding + 28, oy + (self.option_height - text.get_height()) // 2))