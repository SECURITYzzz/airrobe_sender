import asyncio
import json
import os
import threading
import tkinter as tk
from json import JSONDecodeError
from tkinter import filedialog, messagebox, ttk

from loguru import logger

from airrobe_sender import AirrobeSender
from config import (
    DEFAULT_FIRST_PAGE,
    DEFAULT_LAST_PAGE,
    SETTINGS_RELATIVE_PATH,
    UI_WINDOW_TITLE,
    UI_BG_COLOR,
    UI_ACCENT_COLOR,
    UI_TEXT_COLOR,
    UI_FONT_FAMILY,
    UI_FONT_SIZE_NORMAL,
    UI_FONT_SIZE_TITLE,
    UI_PADDING_LARGE,
    UI_PADDING_MEDIUM,
    UI_PADDING_SMALL,
    UI_TEXT_HEIGHT,
    UI_TEXT_WIDTH,
    UI_ENTRY_WIDTH,
)
from db import create_db
from utils import ensure_path_exists, get_abspath

DEFAULT_SETTINGS: dict = {
    "message": "",
    "cookie": "",
    "first_page": str(DEFAULT_FIRST_PAGE),
    "last_page": str(DEFAULT_LAST_PAGE),
    "proxies": [],
    "proxies_filename": "Select file",
}


def load_settings() -> dict:
    path = get_abspath(SETTINGS_RELATIVE_PATH)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {**DEFAULT_SETTINGS, **data}  # saved values override defaults
    except FileNotFoundError as exc:
        logger.warning(f"Could not load settings: {exc}")
    except JSONDecodeError:
        pass
    return DEFAULT_SETTINGS.copy()


def save_settings(settings: dict) -> None:
    path = get_abspath(SETTINGS_RELATIVE_PATH)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
    except OSError as exc:
        logger.error(exc)


class App(tk.Tk):
    def __init__(self, db) -> None:
        super().__init__()
        self._db = db
        self.title(UI_WINDOW_TITLE)
        self.resizable(False, False)
        self.configure(bg=UI_BG_COLOR)

        self._setup_styles()

        settings = load_settings()
        self._proxies: list[str] = settings["proxies"]

        self._first_page = tk.StringVar(value=settings["first_page"])
        self._last_page = tk.StringVar(value=settings["last_page"])
        self._proxies_filename = tk.StringVar(value=settings["proxies_filename"])

        self._sender: AirrobeSender | None = None

        self._build_ui(settings)

    def _setup_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Title.TLabel",
            font=(UI_FONT_FAMILY, UI_FONT_SIZE_TITLE, "bold"),
            background=UI_BG_COLOR,
            foreground=UI_TEXT_COLOR
        )

        style.configure(
            "Action.TButton",
            font=(UI_FONT_FAMILY, UI_FONT_SIZE_NORMAL),
            padding=(20, 8)
        )

        style.configure(
            "Secondary.TButton",
            font=(UI_FONT_FAMILY, UI_FONT_SIZE_NORMAL),
            padding=(15, 6)
        )

        style.configure(
            "Modern.TEntry",
            fieldbackground="white",
            borderwidth=1,
            relief="solid"
        )

    def _build_ui(self, settings: dict) -> None:
        main_frame = ttk.Frame(self, padding=str(UI_PADDING_LARGE))
        main_frame.grid(row=0, column=0)

        message_frame = ttk.LabelFrame(
            main_frame,
            text="Message",
            padding=str(UI_PADDING_MEDIUM)
        )
        message_frame.grid(
            row=0, column=0, columnspan=2,
            pady=(0, UI_PADDING_MEDIUM)
        )

        self._message_entry = tk.Text(
            message_frame,
            height=UI_TEXT_HEIGHT,
            width=UI_TEXT_WIDTH,
            font=(UI_FONT_FAMILY, UI_FONT_SIZE_NORMAL),
            relief="flat",
            borderwidth=1,
            bg="white",
            fg=UI_TEXT_COLOR,
            selectbackground=UI_ACCENT_COLOR,
            selectforeground="white"
        )
        self._message_entry.insert(tk.INSERT, settings["message"])
        self._message_entry.pack(fill=tk.BOTH, expand=True)

        cookie_frame = ttk.LabelFrame(
            main_frame,
            text="Cookie",
            padding=str(UI_PADDING_MEDIUM)
        )
        cookie_frame.grid(
            row=0, column=2, columnspan=2,
            pady=(0, UI_PADDING_MEDIUM)
        )

        self._cookie_entry = tk.Text(
            cookie_frame,
            height=UI_TEXT_HEIGHT,
            width=UI_TEXT_WIDTH,
            font=(UI_FONT_FAMILY, UI_FONT_SIZE_NORMAL),
            relief="flat",
            borderwidth=1,
            bg="white",
            fg=UI_TEXT_COLOR,
            selectbackground=UI_ACCENT_COLOR,
            selectforeground="white"
        )
        self._cookie_entry.insert(tk.INSERT, settings["cookie"])
        self._cookie_entry.pack(fill=tk.BOTH, expand=True)

        settings_frame = ttk.LabelFrame(
            main_frame,
            text="Settings",
            padding=str(UI_PADDING_MEDIUM)
        )
        settings_frame.grid(
            row=1, column=0, columnspan=4,
            pady=(0, UI_PADDING_MEDIUM)
        )

        ttk.Label(
            settings_frame,
            text="First page:",
            style="Title.TLabel"
        ).grid(
            row=0, column=0, sticky=tk.W,
            padx=(0, UI_PADDING_SMALL), pady=5
        )
        first_page_entry = ttk.Entry(
            settings_frame,
            textvariable=self._first_page,
            width=UI_ENTRY_WIDTH,
            style="Modern.TEntry"
        )
        first_page_entry.grid(
            row=0, column=1, sticky=tk.W,
            padx=(0, UI_PADDING_LARGE), pady=5
        )

        ttk.Label(
            settings_frame,
            text="Last page:",
            style="Title.TLabel"
        ).grid(
            row=0, column=2, sticky=tk.W,
            padx=(0, UI_PADDING_SMALL), pady=5
        )
        last_page_entry = ttk.Entry(
            settings_frame,
            textvariable=self._last_page,
            width=UI_ENTRY_WIDTH,
            style="Modern.TEntry"
        )
        last_page_entry.grid(row=0, column=3, sticky=tk.W, pady=5)

        ttk.Label(
            settings_frame,
            text="Proxies:",
            style="Title.TLabel"
        ).grid(
            row=1, column=0, sticky=tk.W,
            padx=(0, UI_PADDING_SMALL), pady=5
        )

        proxy_button_frame = ttk.Frame(settings_frame)
        proxy_button_frame.grid(
            row=1, column=1, columnspan=3,
            sticky=tk.W, pady=5
        )

        proxy_button = ttk.Button(
            proxy_button_frame,
            textvariable=self._proxies_filename,
            command=self._select_proxies_file,
            style="Secondary.TButton"
        )
        proxy_button.pack()

        button_frame = ttk.Frame(main_frame)
        button_frame.grid(
            row=2, column=0, columnspan=4,
            pady=(UI_PADDING_SMALL, 0)
        )

        save_button = ttk.Button(
            button_frame,
            text="Save",
            command=self._on_save,
            style="Action.TButton"
        )
        save_button.pack(side=tk.LEFT, padx=(0, UI_PADDING_SMALL))

        self._start_button = ttk.Button(
            button_frame,
            text="Start",
            command=self._on_start,
            style="Action.TButton"
        )
        self._start_button.pack(side=tk.LEFT, padx=(0, UI_PADDING_SMALL))

        self._stop_button = ttk.Button(
            button_frame,
            text="Stop",
            command=self._on_stop,
            style="Action.TButton",
            state=tk.DISABLED,
        )
        self._stop_button.pack(side=tk.LEFT)

        self.columnconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.columnconfigure(2, weight=1)
        main_frame.columnconfigure(3, weight=1)

    def _on_start(self) -> None:
        message = self._message_entry.get("1.0", "end").strip()
        cookie_str = self._cookie_entry.get("1.0", "end").strip()
        first_page_raw = self._first_page.get()
        last_page_raw = self._last_page.get()

        if not (message and cookie_str and self._proxies):
            self._show_error("Please fill in all fields: message, cookie, and proxies.")
            return

        try:
            first_page = int(first_page_raw) if first_page_raw else DEFAULT_FIRST_PAGE
            last_page = int(last_page_raw) if last_page_raw else DEFAULT_LAST_PAGE
        except ValueError:
            self._show_error("Page numbers must be integers.")
            return

        if first_page > last_page:
            self._show_error("First page cannot be greater than last page.")
            return

        try:
            cookies = {pair.split('=')[0]: pair.split('=')[1] for pair in cookie_str.split('; ')}
        except (ValueError, IndexError):
            self._show_error("Cookie must be in header format (key=value; key=value).")
            return

        self._sender = AirrobeSender(proxies=self._proxies, cookies=cookies, db=self._db)
        self._start_button.configure(state=tk.DISABLED)
        self._stop_button.configure(state=tk.NORMAL)

        # separate thread with its own event loop to avoid blocking the GUI
        def worker() -> None:
            asyncio.run(self._sender.run(
                message=message,
                first_page=first_page,
                last_page=last_page,
            ))
            self._on_worker_done()

        threading.Thread(target=worker, daemon=True).start()

    def _on_stop(self) -> None:
        if self._sender:
            self._sender.request_stop()
            self._stop_button.configure(state=tk.DISABLED)

    def _on_worker_done(self) -> None:
        self._sender = None
        self._start_button.configure(state=tk.NORMAL)
        self._stop_button.configure(state=tk.DISABLED)

    def _select_proxies_file(self) -> None:
        filepath = filedialog.askopenfilename(
            title="Select proxy file",
            filetypes=(("Text files", "*.txt"), ("All files", "*.*")),
        )
        if not filepath:
            return
        with open(filepath, "r", encoding="utf-8") as f:
            self._proxies = f.read().split()
        self._proxies_filename.set(os.path.basename(filepath))

    def _on_save(self) -> None:
        save_settings({
            "message": self._message_entry.get("1.0", tk.END),
            "cookie": self._cookie_entry.get("1.0", tk.END),
            "first_page": self._first_page.get(),
            "last_page": self._last_page.get(),
            "proxies": self._proxies,
            "proxies_filename": self._proxies_filename.get(),
        })
        messagebox.showinfo("Success", "Settings saved!")

    @staticmethod
    def _show_error(message: str) -> None:
        messagebox.showerror("Error", message)
        logger.error(message)


def main() -> None:
    ensure_path_exists(SETTINGS_RELATIVE_PATH)
    db = create_db()
    app = App(db=db)
    app.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        logger.exception(exc)
