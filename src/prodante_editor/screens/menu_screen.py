"""Drop-down menu, implemented as a transparent modal screen.

Using a modal screen gives us focus trapping, Escape handling and
click-outside-to-close for free, and keeps the main layout untouched.
"""

from __future__ import annotations

from dataclasses import dataclass

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from ..menus import Menu


@dataclass(frozen=True)
class MenuResult:
    """What the user did with an open menu."""

    action: str | None = None  # Chosen app action
    move: int = 0  # -1 / +1: open the previous / next menu (Left / Right keys)
    click_x: int | None = None  # Clicked on the menu bar at this column


class MenuScreen(ModalScreen[MenuResult]):
    BINDINGS = [
        Binding("escape", "close", "Close menu", show=False),
        Binding("left", "move(-1)", show=False),
        Binding("right", "move(1)", show=False),
    ]

    def __init__(self, menu: Menu, x: int, checked: dict[str, bool]) -> None:
        super().__init__()
        self.menu = menu
        self.x = x
        self.checked = checked

    def compose(self) -> ComposeResult:
        width = max(len(i.label) for i in self.menu.items) + max(
            (len(i.shortcut) for i in self.menu.items), default=0
        ) + 6
        options = []
        for item in self.menu.items:
            mark = "✓ " if item.toggle and self.checked.get(item.toggle) else "  "
            prompt = Text(mark + item.label)
            prompt.append(" " * (width - len(item.label) - len(item.shortcut) - 2))
            prompt.append(item.shortcut, style="dim")
            options.append(Option(prompt, id=item.action))
        option_list = OptionList(*options, id="menu-dropdown")
        option_list.styles.offset = (self.x, 1)
        yield option_list

    def on_mount(self) -> None:
        dropdown = self.query_one(OptionList)
        dropdown.highlighted = 0
        dropdown.focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        self.dismiss(MenuResult(action=event.option.id))

    def on_click(self, event: events.Click) -> None:
        dropdown = self.query_one(OptionList)
        if dropdown.region.contains(event.screen_x, event.screen_y):
            return
        # Click on the menu bar row (y == 0) may open a different menu.
        self.dismiss(MenuResult(click_x=event.screen_x if event.screen_y == 0 else None))

    def action_close(self) -> None:
        self.dismiss(MenuResult())

    def action_move(self, direction: int) -> None:
        self.dismiss(MenuResult(move=direction))
