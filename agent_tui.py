"""
Terminal UI for the Instagram Chat Agent, styled after the X BLOCKER terminal look
(black background, neon red panels, boot checklist, keyboard menus).

This file only presents. Every action is a call into the ORIGINAL agent module, which is
passed in as `agent`. The calls run in the same order as the original __main__ block:

    setup_folders -> mode (CURRENT_MODE) -> load_upgrades -> load_typing_state
    -> sync_feeding -> judge_bot_gender -> start_stark_module

print() and stderr output from the agent is captured by LogBus and shown live in the
output panel. This file writes no log lines of its own, except the traceback report
when an original step raises, so errors are shown and never hidden.

Layout (top to bottom):
  Header
  Brand panel: ASCII logo, selected mode, dev contact
  Live output (left)  |  INIT SEQUENCE checklist (right)
  Status bar: real state from the running step
  Footer: keyboard controls
"""
from __future__ import annotations

import io
import os
import sys
import threading
import traceback

from rich.console import Group
from rich.panel import Panel
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import Screen
from textual.widgets import Footer, Header, RichLog, Static

NEON = "#ff1744"
SUCCESS = "#00e676"
WARNING = "#ffea00"
MUTED = "#8a8a8a"
FAILURE_ANSI = "\033[38;5;196m"   # agent ke ANSI red ke saath match karta hai

BANNER_PALETTE = ["#ff1744", "#ff4569", "#ff5252", "#ff1744", "#d50000"]
BANNER_FRAMES = 12

MODE_CHOICES = (
    ("normal", "NORMAL CHAT", "Emojis where they fit, friendly and casual tone."),
    ("business", "BUSINESS MODE", "No emojis, professional tone, product list and client logs."),
)
MODE_LABELS = {"normal": "NORMAL CHAT", "business": "BUSINESS MODE"}

# Checklist: (checklist index, label). Index 1 is the mode selection, not a function call.
STEP_LABELS = (
    "setup_folders()",
    "mode -> CURRENT_MODE",
    "load_upgrades()",
    "load_typing_state()",
    "sync_feeding()",
    "judge_bot_gender()",
    "start_stark_module()",
)
BOOT_MARKS = {
    "pending": ("[ ]", MUTED),
    "running": ("[~]", WARNING),
    "ok": ("[✓]", SUCCESS),
    "fail": ("[✗]", NEON),
}
STATUS_STYLE = {
    "idle": MUTED,
    "running": WARNING,
    "ok": SUCCESS,
    "monitoring": SUCCESS,
    "failed": f"bold {NEON}",
}

APP_CSS = """
Screen {
    background: #000000;
    color: #e6e6e6;
}
Header {
    background: #000000;
    color: #ff1744;
}
Footer {
    background: #000000;
}
#banner {
    width: auto;
    height: auto;
}
#banner-sub {
    width: auto;
    height: auto;
    margin-top: 1;
}
#mode-logo {
    width: auto;
    height: auto;
}
#mode-menu {
    width: 88;
    height: auto;
    margin-top: 1;
}
#brand {
    width: 100%;
    height: auto;
}
#middle {
    height: 1fr;
}
#output {
    width: 1fr;
    height: 100%;
    border: round #ff1744;
    padding: 0 1;
    background: #000000;
}
#checklist {
    width: 42;
    height: auto;
}
#statusbar {
    width: 100%;
    height: 3;
    border: round #ff1744;
    padding: 0 1;
}
"""


def _start_thread(target, name: str) -> None:
    threading.Thread(target=target, name=name, daemon=True).start()


class LogBus:
    """Thread-safe stand-in for sys.stdout / sys.stderr.

    Agent threads write here. Complete lines are queued, and the UI drains the queue on a timer,
    so agent threads never block on the UI.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._partial = ""
        self._pending: list[str] = []
        self.encoding = "utf-8"
        self.errors = "replace"

    def write(self, data) -> int:
        if not isinstance(data, str):
            data = str(data)
        if not data:
            return 0
        with self._lock:
            *done, self._partial = (self._partial + data).split("\n")
            self._pending.extend(done)
        return len(data)

    def flush(self) -> None:
        pass

    def isatty(self) -> bool:
        return False

    def writable(self) -> bool:
        return True

    def fileno(self) -> int:
        raise io.UnsupportedOperation("agent output is shown inside the terminal UI")

    def drain(self) -> list[str]:
        with self._lock:
            lines, self._pending = self._pending, []
        return lines


def checklist_renderable(states: list[str]) -> Panel:
    rows = []
    for label, state in zip(STEP_LABELS, states):
        mark, style = BOOT_MARKS[state]
        rows.append(Text.assemble((f"{mark} ", style), (label, "bold white" if state != "pending" else MUTED)))
    return Panel(Group(*rows), title="INIT SEQUENCE", title_align="left", border_style=NEON)


def logo_lines(agent, style: str) -> list[Text]:
    return [Text(line, style=style) for line in agent.BANNER_WIDE]


class BannerScreen(Screen):
    """Startup animation. Moves on when the animation has run and setup_folders() has finished."""

    def compose(self) -> ComposeResult:
        yield Static(id="banner")
        yield Static(id="banner-sub")

    def on_mount(self) -> None:
        self._frame = 0
        self.query_one("#banner-sub", Static).update(
            Text(f"Dev: {self.app.agent.DEV_EMAIL}", style=MUTED)
        )
        self._timer = self.set_interval(0.12, self._tick)
        self._tick()

    def _tick(self) -> None:
        self._frame += 1
        palette = BANNER_PALETTE
        lines = [
            Text(line, style=f"bold {palette[(i + self._frame) % len(palette)]}")
            for i, line in enumerate(self.app.agent.BANNER_WIDE)
        ]
        self.query_one("#banner", Static).update(Group(*lines))
        if self._frame >= BANNER_FRAMES and self.app.setup_finished():
            self._timer.stop()
            self.app.show_next_screen()


class ModeScreen(Screen):
    """Mode selector. Keys: up/down + Enter, or 1 / 2 for a quick pick."""

    BINDINGS = [
        Binding("up", "move(-1)", "Up", show=False),
        Binding("down", "move(1)", "Down", show=False),
        Binding("enter", "confirm", "Select"),
        Binding("1", "pick(0)", "Normal", show=False),
        Binding("2", "pick(1)", "Business", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.index = 0

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        yield Static(id="mode-logo")
        yield Static(id="mode-menu")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#mode-logo", Static).update(Group(*logo_lines(self.app.agent, f"bold {NEON}")))
        self._render_menu()

    def _render_menu(self) -> None:
        rows = []
        for i, (_, label, desc) in enumerate(MODE_CHOICES):
            selected = i == self.index
            marker = "▶" if selected else " "
            style = f"bold {NEON}" if selected else "white"
            rows.append(Text(f"{marker} [{i + 1}] {label}", style=style))
            rows.append(Text(f"      {desc}", style=MUTED))
            rows.append(Text(""))
        self.query_one("#mode-menu", Static).update(
            Panel(
                Group(*rows),
                title="SELECT MODE",
                title_align="left",
                subtitle="↑ ↓ move · Enter select · 1 / 2 quick pick · q quit",
                border_style=NEON,
            )
        )

    def action_move(self, delta: int) -> None:
        self.index = (self.index + delta) % len(MODE_CHOICES)
        self._render_menu()

    def action_confirm(self) -> None:
        self.app.choose_mode(MODE_CHOICES[self.index][0])

    def action_pick(self, index: int) -> None:
        self.index = index
        self._render_menu()
        self.app.choose_mode(MODE_CHOICES[index][0])


class MainScreen(Screen):
    """Live output, init checklist and status bar."""

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static(id="brand")
        with Horizontal(id="middle"):
            yield RichLog(id="output", highlight=False, markup=False, wrap=True, max_lines=5000)
            yield Static(id="checklist")
        yield Static(id="statusbar")
        yield Footer()

    def on_mount(self) -> None:
        self._log = self.query_one("#output", RichLog)
        self.query_one("#brand", Static).update(self._brand())
        self._pump()
        self._refresh_side()
        self.set_interval(0.1, self._pump)
        self.set_interval(0.25, self._refresh_side)

    def _brand(self) -> Panel:
        a = self.app.agent
        mode = MODE_LABELS.get(self.app.mode, "NOT SELECTED")
        info = Text.assemble(
            ("MODE ", MUTED), (mode, f"bold {NEON}"),
            ("    DEV ", MUTED), (a.DEV_EMAIL, "white"),
            ("    APP ", MUTED), (a.APP_NAME, "white"),
        )
        return Panel(
            Group(*logo_lines(a, f"bold {NEON}"), Text(""), info),
            title="INSTAGRAM AGENT",
            title_align="left",
            border_style=NEON,
        )

    def _pump(self) -> None:
        for line in self.app.bus.drain():
            self._log.write(Text.from_ansi(line))

    def _refresh_side(self) -> None:
        self.query_one("#checklist", Static).update(checklist_renderable(self.app.step_states()))
        kind, text = self.app.status()
        self.query_one("#statusbar", Static).update(Text(text, style=STATUS_STYLE.get(kind, MUTED)))


class AgentTUI(App):
    CSS = APP_CSS
    TITLE = "INSTAGRAM AGENT"
    ENABLE_COMMAND_PALETTE = False   # no ^p palette: the footer shows only this app's keys
    BINDINGS = [
        Binding("q", "quit_app", "Quit"),
        Binding("ctrl+q", "quit_app", "Quit", show=False),
    ]

    def __init__(self, agent, bus: LogBus) -> None:
        super().__init__()
        self.agent = agent
        self.bus = bus
        self.mode: str | None = None
        self._lock = threading.Lock()
        self._states = ["pending"] * len(STEP_LABELS)
        self._status: tuple[str, str] = ("idle", "Starting")
        self._init_started = False

    # ---- shared state (written by agent threads, read by UI timers) ----

    def set_step(self, index: int, state: str) -> None:
        with self._lock:
            self._states[index] = state

    def step_states(self) -> list[str]:
        with self._lock:
            return list(self._states)

    def set_status(self, kind: str, text: str) -> None:
        with self._lock:
            self._status = (kind, text)

    def status(self) -> tuple[str, str]:
        with self._lock:
            return self._status

    def setup_finished(self) -> bool:
        return self.step_states()[0] in ("ok", "fail")

    # ---- lifecycle ----

    def on_mount(self) -> None:
        # Inside Textual's message loop, stdout is captured by Textual. Replacing it here
        # means it stays ours until the app exits. Textual restores the original on exit.
        sys.stdout = self.bus
        sys.stderr = self.bus

        self.set_step(0, "running")
        self.set_status("running", "RUNNING  setup_folders()")
        self.push_screen(BannerScreen())
        _start_thread(self._setup_worker, "agent-setup")

    def show_next_screen(self) -> None:
        if self.step_states()[0] == "fail":
            self.switch_screen(MainScreen())
        else:
            self.set_status("idle", "WAITING  select a mode")
            self.switch_screen(ModeScreen())

    def choose_mode(self, mode: str) -> None:
        # The exact selection goes into the original CURRENT_MODE global of the agent module.
        self.agent.CURRENT_MODE = mode
        self.mode = mode
        self.set_step(1, "ok")
        self.switch_screen(MainScreen())
        if not self._init_started:
            self._init_started = True
            _start_thread(self._init_worker, "agent-init")

    def action_quit_app(self) -> None:
        self.exit()

    # ---- workers (plain daemon threads; they never touch widgets directly) ----

    def report_exception(self, label: str, exc: BaseException) -> None:
        """Shows the real exception and traceback in the live output. Nothing is hidden."""
        red, reset = FAILURE_ANSI, self.agent.RESET
        print(f"{red}[UI] {label} stopped: {type(exc).__name__}: {exc}{reset}")
        for block in traceback.format_exception(type(exc), exc, exc.__traceback__):
            for line in block.rstrip().splitlines():
                print(f"{red}{line}{reset}")

    def _setup_worker(self) -> None:
        a = self.agent
        try:
            a.setup_folders()
            # Same three lines as the original __main__ block
            print(f"{a.FIRE_COLORS[2]}Script path: {os.path.abspath(a.__file__)}{a.RESET}")
            print(f"{a.FIRE_COLORS[2]}Bot folder : {a.DRIVE_ROOT}{a.RESET}")
            media = os.path.join(a.DRIVE_ROOT, "Media")
            print(f"{a.FIRE_COLORS[2]}Media folder: {media} (exists: {os.path.isdir(media)}){a.RESET}")
        except Exception as exc:
            self.report_exception("setup_folders()", exc)
            self.set_step(0, "fail")
            self.set_status("failed", "FAILED  setup_folders()  see the log, press q to quit")
            return
        self.set_step(0, "ok")

    def _init_worker(self) -> None:
        a = self.agent

        def load_typing() -> None:
            a.TYPING_STATE.update(a.load_typing_state())

        def judge_gender() -> None:
            a.BOT_GENDER = a.judge_bot_gender()

        def mode_summary() -> None:
            print(
                f"{a.FIRE_COLORS[2]}Mode: {a.CURRENT_MODE.upper()} | Gender: {a.BOT_GENDER} "
                f"| Folder: {a.DRIVE_ROOT}{a.RESET}"
            )

        def start_browser() -> None:
            print(a.start_stark_module())

        # Same order as the original __main__ block. Index is the checklist row (None = no row).
        steps = [
            (2, "load_upgrades()", a.load_upgrades),
            (3, "load_typing_state()", load_typing),
            (4, "sync_feeding()", a.sync_feeding),
            (5, "judge_bot_gender()", judge_gender),
            (None, "mode summary", mode_summary),
            (6, "start_stark_module()", start_browser),
        ]
        total = len(steps)
        for number, (index, label, fn) in enumerate(steps, start=1):
            if index is not None:
                self.set_step(index, "running")
            self.set_status("running", f"RUNNING  {label}   step {number}/{total}")
            try:
                fn()
            except Exception as exc:
                self.report_exception(label, exc)
                if index is not None:
                    self.set_step(index, "fail")
                self.set_status("failed", f"FAILED  {label}  see the log, press q to quit")
                return
            if index is not None:
                self.set_step(index, "ok")

        self.set_status("monitoring", "MONITORING  start_stark_module() returned, monitor thread is running")


def run_tui(agent) -> None:
    """Runs the terminal UI for the given (already imported) agent module."""
    bus = LogBus()
    real_stdout, real_stderr = sys.stdout, sys.stderr
    try:
        AgentTUI(agent, bus).run()
    finally:
        sys.stdout, sys.stderr = real_stdout, real_stderr
