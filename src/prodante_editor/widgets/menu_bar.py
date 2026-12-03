"""Top menu bar: a row of clickable menu titles."""

from __future__ import annotations

from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.message import Message
from textual.widgets import Static

from ..menus import Menu


class MenuTitle(Static):
    """A single clickable title in the menu bar (e.g. "File")."""

    def __init__(self, menu: Menu) -> None:
        super().__init__(f" {menu.title} ", id=f"menu-title-{menu.id}", classes="menu-title")
        self.menu = menu

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.post_message(MenuBar.MenuRequested(self.menu))


class SidebarToggle(Static):
    """The ☰ button that shows / hides the explorer sidebar."""

    def __init__(self) -> None:
        super().__init__(" ☰ ", id="sidebar-toggle")
        self.tooltip = "Toggle Explorer (Ctrl+B)"

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.post_message(MenuBar.SidebarToggleRequested())


class MenuBar(Horizontal):
    """Horizontal bar listing the menus plus the application name."""

    class SidebarToggleRequested(Message):
        """Posted when the ☰ button is clicked."""

    class MenuRequested(Message):
        """Posted when the user asks to open ``menu``."""

        def __init__(self, menu: Menu) -> None:
            super().__init__()
            self.menu = menu

    def __init__(self, menus: tuple[Menu, ...], app_title: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self.menus = menus
        self.app_title = app_title

    def compose(self) -> ComposeResult:
        yield SidebarToggle()
        for menu in self.menus:
            yield MenuTitle(menu)
        yield Static(self.app_title, id="menu-app-title")

    def title_widget(self, menu: Menu) -> MenuTitle:
        return self.query_one(f"#menu-title-{menu.id}", MenuTitle)

    def menu_at_x(self, screen_x: int) -> Menu | None:
        """Return the menu whose title is under screen column ``screen_x``."""
        for title in self.query(MenuTitle):
            region = title.region
            if region.x <= screen_x < region.right:
                return title.menu
        return None

    def set_active(self, menu: Menu | None) -> None:
        for title in self.query(MenuTitle):
            title.set_class(title.menu is menu, "-active")
