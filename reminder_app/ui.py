import calendar
from datetime import datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from reminder_app.models import Reminder
from reminder_app.notifier import send_reminder
from reminder_app.storage import (
    add_reminder,
    delete_reminder,
    get_due_pending_reminders,
    get_reminder_by_id,
    initialize_database,
    list_recent_reminders,
    mark_reminder_failed,
    mark_reminder_sent,
    snooze_reminder,
    update_reminder,
)

DISPLAY_DATETIME_FMT = "%Y-%m-%d %I:%M %p"

BG_APP = "#0F2744"
BG_PANEL = "#173B63"
BG_INPUT = "#1F4A78"
BG_ROW_A = "#1A416B"
BG_ROW_B = "#204A79"
FG_PRIMARY = "#F1F6FF"
FG_MUTED = "#C7D9F5"
BORDER = "#3F6EA1"

ACCENT_BLUE = "#0A84FF"
ACCENT_BLUE_GLOW = "#5BA8FF"
ACCENT_CRIMSON = "#FF3B30"
ACCENT_AMBER = "#FFB340"
ACCENT_SILVER = "#EBEBF5"


class ReminderApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Reminder App")
        self.geometry("1220x760")
        self.minsize(900, 620)
        self.configure(bg=BG_APP)

        self.style = ttk.Style(self)
        self._configure_styles()

        self.db_path = Path(__file__).resolve().parent.parent / "data" / "reminders.db"
        initialize_database(self.db_path)

        self.title_var = tk.StringVar()
        self.email_to_var = tk.StringVar()
        self.phone_to_var = tk.StringVar()
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._refresh_table())
        self.due_display_var = tk.StringVar()

        self.selected_due = datetime.now() + timedelta(minutes=30)
        self.editing_reminder_id: int | None = None
        self.hover_item_id: str | None = None
        self.reminder_cache: dict[int, Reminder] = {}

        self.channel_vars: dict[str, tk.BooleanVar] = {
            "popup": tk.BooleanVar(value=True),
            "email": tk.BooleanVar(value=False),
            "sms": tk.BooleanVar(value=False),
        }
        self.channel_buttons: dict[str, tk.Checkbutton] = {}

        self._set_due_datetime(self.selected_due)
        self._build_layout()
        self._refresh_channel_pills()
        self._refresh_table()
        self.after(5000, self._poll_due_reminders)

    def _configure_styles(self) -> None:
        self.style.theme_use("clam")

        self.style.configure("App.TFrame", background=BG_APP)
        self.style.configure("Panel.TFrame", background=BG_PANEL)

        self.style.configure(
            "Header.TLabel",
            background=BG_PANEL,
            foreground=FG_PRIMARY,
            font=("Helvetica Neue", 18, "bold"),
        )
        self.style.configure(
            "Subtle.TLabel",
            background=BG_PANEL,
            foreground=FG_MUTED,
            font=("Helvetica Neue", 11),
        )

        self.style.configure(
            "Treeview",
            background=BG_ROW_A,
            fieldbackground=BG_ROW_A,
            foreground=FG_PRIMARY,
            borderwidth=0,
            rowheight=36,
            font=("Helvetica Neue", 11),
        )
        self.style.configure(
            "Treeview.Heading",
            background=BG_PANEL,
            foreground=FG_PRIMARY,
            borderwidth=0,
            font=("Helvetica Neue", 12, "bold"),
            padding=(8, 10),
        )
        self.style.map(
            "Treeview.Heading",
            background=[("active", BG_PANEL), ("pressed", BG_PANEL)],
            foreground=[("active", FG_PRIMARY), ("pressed", FG_PRIMARY)],
        )
        self.style.map(
            "Treeview",
            background=[("selected", "#2A5A8F")],
            foreground=[("selected", FG_PRIMARY)],
        )

        self.style.configure(
            "Modern.Vertical.TScrollbar",
            troughcolor="#16385D",
            background="#3D6A98",
            bordercolor="#2D5886",
            arrowcolor=FG_PRIMARY,
            lightcolor="#4E7BAA",
            darkcolor="#2B527D",
            gripcount=0,
            arrowsize=14,
        )
        self.style.map(
            "Modern.Vertical.TScrollbar",
            background=[("active", "#5B89BA")],
        )

        self.style.configure(
            "Modern.Horizontal.TScrollbar",
            troughcolor="#16385D",
            background="#3D6A98",
            bordercolor="#2D5886",
            arrowcolor=FG_PRIMARY,
            lightcolor="#4E7BAA",
            darkcolor="#2B527D",
            gripcount=0,
            arrowsize=14,
        )
        self.style.map(
            "Modern.Horizontal.TScrollbar",
            background=[("active", "#5B89BA")],
        )

    def _create_input(self, parent: tk.Widget, textvariable: tk.StringVar, width: int = 24) -> tk.Entry:
        entry = tk.Entry(
            parent,
            textvariable=textvariable,
            bg=BG_INPUT,
            fg=FG_PRIMARY,
            insertbackground=FG_PRIMARY,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT_BLUE,
            font=("Helvetica Neue", 11),
            width=width,
        )
        return entry

    def _build_layout(self) -> None:
        root = ttk.Frame(self, style="App.TFrame", padding=16)
        root.pack(fill=tk.BOTH, expand=True)
        root.columnconfigure(0, weight=0, minsize=360)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        left = ttk.Frame(root, style="Panel.TFrame", padding=16)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.columnconfigure(0, weight=1)

        ttk.Label(left, text="Create New", style="Header.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 2)
        )
        subtitle = ttk.Label(
            left,
            text="Build reminders with polished controls and quick delivery channels.",
            style="Subtle.TLabel",
            wraplength=320,
            justify=tk.LEFT,
        )
        subtitle.grid(row=1, column=0, sticky="w", pady=(0, 14))

        self._left_label(left, "Title", 2)
        self._create_input(left, self.title_var).grid(row=3, column=0, sticky="ew", pady=(6, 12))

        self._left_label(left, "Notes", 4)
        self.notes_text = tk.Text(
            left,
            height=5,
            wrap="word",
            bg=BG_INPUT,
            fg=FG_PRIMARY,
            insertbackground=FG_PRIMARY,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT_BLUE,
            padx=10,
            pady=8,
            font=("Helvetica Neue", 11),
        )
        self.notes_text.grid(row=5, column=0, sticky="ew", pady=(6, 12))

        self._left_label(left, "Due", 6)
        due_wrap = tk.Frame(
            left,
            bg=BG_INPUT,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT_BLUE_GLOW,
            bd=0,
        )
        due_wrap.grid(row=7, column=0, sticky="ew", pady=(6, 12))

        self.due_button = tk.Label(
            due_wrap,
            textvariable=self.due_display_var,
            bg=BG_INPUT,
            fg=FG_PRIMARY,
            padx=10,
            pady=10,
            cursor="hand2",
            anchor="center",
            font=("Helvetica Neue", 12, "bold"),
        )
        self.due_button.pack(fill=tk.X)
        self.due_button.bind("<Button-1>", lambda _event: self._open_due_picker())

        def on_due_enter(_event: tk.Event) -> None:
            due_wrap.configure(highlightbackground=ACCENT_BLUE_GLOW)

        def on_due_leave(_event: tk.Event) -> None:
            due_wrap.configure(highlightbackground=BORDER)

        self.due_button.bind("<Enter>", on_due_enter)
        self.due_button.bind("<Leave>", on_due_leave)

        self._left_label(left, "Channels", 8)
        pills = tk.Frame(left, bg=BG_PANEL)
        pills.grid(row=9, column=0, sticky="w", pady=(8, 12))

        labels = {"email": "email", "sms": "sms", "popup": "popup"}
        for index, key in enumerate(["email", "sms", "popup"]):
            button = tk.Checkbutton(
                pills,
                text=labels[key],
                variable=self.channel_vars[key],
                indicatoron=False,
                command=self._refresh_channel_pills,
                padx=12,
                pady=7,
                bd=0,
                relief=tk.FLAT,
                cursor="hand2",
                font=("Helvetica Neue", 10, "bold"),
            )
            button.grid(row=0, column=index, padx=(0, 8), sticky="w")
            self.channel_buttons[key] = button

        self._left_label(left, "Email", 10)
        self._create_input(left, self.email_to_var).grid(row=11, column=0, sticky="ew", pady=(6, 10))

        self._left_label(left, "Phone", 12)
        self._create_input(left, self.phone_to_var).grid(row=13, column=0, sticky="ew", pady=(6, 14))

        action_row = tk.Frame(left, bg=BG_PANEL)
        action_row.grid(row=14, column=0, sticky="ew")
        action_row.columnconfigure(0, weight=1)
        action_row.columnconfigure(1, weight=1)

        self.add_button = tk.Button(
            action_row,
            text="Add Reminder",
            command=self._handle_add_or_update,
            bg=ACCENT_SILVER,
            fg="#14273F",
            activebackground="#FFFFFF",
            activeforeground="#14273F",
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=10,
            cursor="hand2",
            font=("Helvetica Neue", 12, "bold"),
        )
        self.add_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        tk.Button(
            action_row,
            text="Refresh",
            command=self._refresh_table,
            bg=ACCENT_SILVER,
            fg="#14273F",
            activebackground="#FFFFFF",
            activeforeground="#14273F",
            relief=tk.FLAT,
            bd=0,
            padx=12,
            pady=10,
            cursor="hand2",
            font=("Helvetica Neue", 12, "bold"),
        ).grid(row=0, column=1, sticky="ew")

        right = ttk.Frame(root, style="Panel.TFrame", padding=14)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)

        ttk.Label(right, text="Reminders", style="Header.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8)
        )

        search_row = tk.Frame(right, bg=BG_PANEL)
        search_row.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        search_row.columnconfigure(0, weight=1)

        tk.Label(
            search_row,
            text="Search",
            bg=BG_PANEL,
            fg=FG_MUTED,
            font=("Helvetica Neue", 11, "bold"),
        ).pack(side=tk.LEFT)
        self._create_input(search_row, self.search_var, width=28).pack(side=tk.RIGHT, padx=(10, 0))

        table_wrap = ttk.Frame(right, style="Panel.TFrame")
        table_wrap.grid(row=2, column=0, sticky="nsew")
        table_wrap.columnconfigure(0, weight=1)
        table_wrap.rowconfigure(0, weight=1)

        columns = ("id", "title", "due", "channels", "status", "updated", "actions")
        self.tree = ttk.Treeview(
            table_wrap,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        self.tree.grid(row=0, column=0, sticky="nsew")

        headings = {
            "id": "ID",
            "title": "Title",
            "due": "Due",
            "channels": "Channels",
            "status": "Status",
            "updated": "Last Updated",
            "actions": "Actions",
        }
        for key, text in headings.items():
            self.tree.heading(key, text=text)

        self.tree.column("id", width=46, anchor=tk.CENTER, stretch=False)
        self.tree.column("title", width=170, stretch=True)
        self.tree.column("due", width=170, stretch=True)
        self.tree.column("channels", width=110, stretch=False)
        self.tree.column("status", width=110, anchor=tk.CENTER, stretch=False)
        self.tree.column("updated", width=170, stretch=True)
        self.tree.column("actions", width=170, stretch=False)

        y_scroll = ttk.Scrollbar(
            table_wrap,
            orient=tk.VERTICAL,
            command=self.tree.yview,
            style="Modern.Vertical.TScrollbar",
        )
        y_scroll.grid(row=0, column=1, sticky="ns")

        x_scroll = ttk.Scrollbar(
            table_wrap,
            orient=tk.HORIZONTAL,
            command=self.tree.xview,
            style="Modern.Horizontal.TScrollbar",
        )
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.tag_configure("row_even", background=BG_ROW_A)
        self.tree.tag_configure("row_odd", background=BG_ROW_B)

        self.tree.bind("<Motion>", self._on_tree_motion)
        self.tree.bind("<Leave>", self._on_tree_leave)
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<Double-1>", self._on_tree_double_click)
        self.bind("<Delete>", self._on_delete_key)

    def _left_label(self, parent: tk.Widget, text: str, row: int) -> None:
        tk.Label(
            parent,
            text=text,
            bg=BG_PANEL,
            fg=FG_PRIMARY,
            font=("Helvetica Neue", 12, "bold"),
        ).grid(row=row, column=0, sticky="w")

    def _refresh_channel_pills(self) -> None:
        for key, button in self.channel_buttons.items():
            if self.channel_vars[key].get():
                button.configure(
                    bg=ACCENT_BLUE,
                    fg="#071420",
                    activebackground="#3C9BFF",
                    activeforeground="#071420",
                    selectcolor=ACCENT_BLUE,
                )
            else:
                button.configure(
                    bg=BG_INPUT,
                    fg=FG_MUTED,
                    activebackground="#2D5B90",
                    activeforeground=FG_PRIMARY,
                    selectcolor=BG_INPUT,
                )

    def _set_due_datetime(self, due_dt: datetime) -> None:
        self.selected_due = due_dt.replace(second=0, microsecond=0)
        self.due_display_var.set(self.selected_due.strftime(DISPLAY_DATETIME_FMT))

    def _make_picker_label_button(
        self,
        parent: tk.Widget,
        text: str,
        command,
        bg_color: str,
        fg_color: str,
        active_bg: str,
        width: int = 6,
        pady: int = 6,
    ) -> tk.Label:
        btn = tk.Label(
            parent,
            text=text,
            bg=bg_color,
            fg=fg_color,
            width=width,
            pady=pady,
            cursor="hand2",
            relief=tk.FLAT,
            font=("Helvetica Neue", 11, "bold"),
        )

        def on_enter(_event: tk.Event) -> None:
            btn.configure(bg=active_bg)

        def on_leave(_event: tk.Event) -> None:
            btn.configure(bg=bg_color)

        btn.bind("<Button-1>", lambda _event: command())
        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        return btn

    def _open_due_picker(self) -> None:
        picker = tk.Toplevel(self)
        picker.title("Pick Due Date and Time")
        picker.transient(self)
        picker.configure(bg=BG_PANEL)
        picker.resizable(False, False)

        current = self.selected_due
        month_var = tk.IntVar(value=current.month)
        year_var = tk.IntVar(value=current.year)
        day_var = tk.IntVar(value=current.day)
        hour_var = tk.StringVar(value=current.strftime("%I"))
        minute_var = tk.StringVar(value=current.strftime("%M"))
        ampm_var = tk.StringVar(value=current.strftime("%p"))
        title_var = tk.StringVar()

        frame = tk.Frame(picker, bg=BG_PANEL, padx=14, pady=14)
        frame.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(frame, bg=BG_PANEL)
        header.pack(fill=tk.X, pady=(0, 8))

        def shift_month(delta: int) -> None:
            month = month_var.get() + delta
            year = year_var.get()
            if month < 1:
                month = 12
                year -= 1
            elif month > 12:
                month = 1
                year += 1
            month_var.set(month)
            year_var.set(year)

            _, max_day = calendar.monthrange(year, month)
            if day_var.get() > max_day:
                day_var.set(max_day)
            render_calendar()

        self._make_picker_label_button(
            header,
            "<",
            lambda: shift_month(-1),
            BG_INPUT,
            FG_PRIMARY,
            "#2D5B90",
            width=4,
        ).pack(side=tk.LEFT)

        tk.Label(
            header,
            textvariable=title_var,
            bg=BG_PANEL,
            fg=FG_PRIMARY,
            font=("Helvetica Neue", 14, "bold"),
        ).pack(side=tk.LEFT, expand=True)

        self._make_picker_label_button(
            header,
            ">",
            lambda: shift_month(1),
            BG_INPUT,
            FG_PRIMARY,
            "#2D5B90",
            width=4,
        ).pack(side=tk.RIGHT)

        calendar_frame = tk.Frame(frame, bg=BG_PANEL)
        calendar_frame.pack(fill=tk.X, pady=(0, 12))

        weekdays = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
        for col, name in enumerate(weekdays):
            tk.Label(
                calendar_frame,
                text=name,
                bg=BG_PANEL,
                fg=FG_MUTED,
                font=("Helvetica Neue", 10, "bold"),
                width=5,
            ).grid(row=0, column=col, pady=(0, 6))

        def select_day(day: int) -> None:
            day_var.set(day)
            render_calendar()

        def render_calendar() -> None:
            for child in calendar_frame.grid_slaves():
                grid_info = child.grid_info()
                if int(grid_info.get("row", 0)) > 0:
                    child.destroy()

            month = month_var.get()
            year = year_var.get()
            title_var.set(datetime(year, month, 1).strftime("%B %Y"))
            first_weekday, days = calendar.monthrange(year, month)

            row = 1
            col = first_weekday
            for index in range(first_weekday):
                tk.Label(calendar_frame, text="", bg=BG_PANEL, width=5).grid(
                    row=row,
                    column=index,
                )
            for day in range(1, days + 1):
                is_selected = day == day_var.get()
                bg_color = ACCENT_BLUE if is_selected else BG_INPUT
                fg_color = "#071420" if is_selected else FG_PRIMARY
                active_bg = ACCENT_BLUE_GLOW if is_selected else "#2D5B90"

                self._make_picker_label_button(
                    calendar_frame,
                    f"{day:02d}",
                    lambda value=day: select_day(value),
                    bg_color,
                    fg_color,
                    active_bg,
                    width=5,
                    pady=5,
                ).grid(row=row, column=col, padx=2, pady=2)

                col += 1
                if col > 6:
                    col = 0
                    row += 1

        time_row = tk.Frame(frame, bg=BG_PANEL)
        time_row.pack(fill=tk.X, pady=(0, 12))

        tk.Label(
            time_row,
            text="Time",
            bg=BG_PANEL,
            fg=FG_PRIMARY,
            font=("Helvetica Neue", 12, "bold"),
        ).pack(side=tk.LEFT)

        hour_box = tk.Spinbox(
            time_row,
            from_=1,
            to=12,
            format="%02.0f",
            wrap=True,
            textvariable=hour_var,
            width=3,
            state="readonly",
            justify=tk.CENTER,
            readonlybackground=BG_INPUT,
            fg=FG_PRIMARY,
            buttonbackground=BG_INPUT,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT_BLUE,
            font=("Helvetica Neue", 12),
        )
        hour_box.pack(side=tk.LEFT, padx=(10, 4))

        tk.Label(time_row, text=":", bg=BG_PANEL, fg=FG_PRIMARY, font=("Helvetica Neue", 12, "bold")).pack(side=tk.LEFT)

        minute_box = tk.Spinbox(
            time_row,
            from_=0,
            to=59,
            format="%02.0f",
            wrap=True,
            textvariable=minute_var,
            width=3,
            state="readonly",
            justify=tk.CENTER,
            readonlybackground=BG_INPUT,
            fg=FG_PRIMARY,
            buttonbackground=BG_INPUT,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT_BLUE,
            font=("Helvetica Neue", 12),
        )
        minute_box.pack(side=tk.LEFT, padx=(4, 4))

        ampm_box = tk.Spinbox(
            time_row,
            values=("AM", "PM"),
            wrap=True,
            textvariable=ampm_var,
            width=4,
            state="readonly",
            justify=tk.CENTER,
            readonlybackground=BG_INPUT,
            fg=FG_PRIMARY,
            buttonbackground=BG_INPUT,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT_BLUE,
            font=("Helvetica Neue", 12),
        )
        ampm_box.pack(side=tk.LEFT, padx=(4, 0))

        footer = tk.Frame(frame, bg=BG_PANEL)
        footer.pack(fill=tk.X)

        def apply_due() -> None:
            try:
                year = year_var.get()
                month = month_var.get()
                day = day_var.get()
                hour = int(hour_var.get())
                minute = int(minute_var.get())
                ampm = ampm_var.get()
            except ValueError:
                messagebox.showerror("Invalid Time", "Please choose a valid time.", parent=picker)
                return

            if hour < 1 or hour > 12 or ampm not in {"AM", "PM"}:
                messagebox.showerror("Invalid Time", "Please choose a valid time.", parent=picker)
                return

            hour_24 = hour % 12
            if ampm == "PM":
                hour_24 += 12

            try:
                chosen = datetime(year, month, day, hour_24, minute)
            except ValueError:
                messagebox.showerror("Invalid Date", "Please choose a valid date.", parent=picker)
                return

            self._set_due_datetime(chosen)
            picker.destroy()

        self._make_picker_label_button(
            footer,
            "Cancel",
            picker.destroy,
            BG_INPUT,
            FG_PRIMARY,
            "#2D5B90",
            width=10,
            pady=9,
        ).pack(side=tk.RIGHT, padx=(8, 0))

        self._make_picker_label_button(
            footer,
            "Apply",
            apply_due,
            ACCENT_BLUE,
            "#071420",
            ACCENT_BLUE_GLOW,
            width=10,
            pady=9,
        ).pack(side=tk.RIGHT)

        render_calendar()

        picker.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() - picker.winfo_width()) // 2
        y = self.winfo_y() + (self.winfo_height() - picker.winfo_height()) // 2
        picker.geometry(f"+{max(0, x)}+{max(0, y)}")

        picker.grab_set()
        picker.focus_force()

    def _selected_channels(self) -> list[str]:
        return [name for name, var in self.channel_vars.items() if var.get()]

    def _set_channels(self, channels: list[str]) -> None:
        normalized = {channel.strip().lower() for channel in channels}
        for key, var in self.channel_vars.items():
            var.set(key in normalized)
        self._refresh_channel_pills()

    def _handle_add_or_update(self) -> None:
        title = self.title_var.get().strip()
        notes = self.notes_text.get("1.0", tk.END).strip()
        channels = self._selected_channels()
        email_to = self.email_to_var.get().strip() or None
        phone_to = self.phone_to_var.get().strip() or None

        if not title:
            messagebox.showerror("Validation Error", "Please enter a reminder title.")
            return

        if not channels:
            messagebox.showerror("Validation Error", "Enable at least one channel.")
            return

        if "email" in channels and not email_to:
            messagebox.showerror("Validation Error", "Email channel requires an email recipient.")
            return

        if "sms" in channels and not phone_to:
            messagebox.showerror("Validation Error", "SMS channel requires a phone number.")
            return

        reminder = Reminder(
            id=self.editing_reminder_id,
            title=title,
            notes=notes,
            due_at=self.selected_due,
            channels=channels,
            email_to=email_to,
            phone_to=phone_to,
        )

        if self.editing_reminder_id is None:
            add_reminder(self.db_path, reminder)
            message = "Reminder added."
        else:
            updated = update_reminder(self.db_path, self.editing_reminder_id, reminder)
            if not updated:
                messagebox.showerror("Update Failed", "The selected reminder no longer exists.")
                return
            message = "Reminder updated."

        self._reset_form()
        self._refresh_table()
        messagebox.showinfo("Saved", message)

    def _reset_form(self) -> None:
        self.title_var.set("")
        self.notes_text.delete("1.0", tk.END)
        self.email_to_var.set("")
        self.phone_to_var.set("")
        self._set_channels(["popup"])
        self._set_due_datetime(datetime.now() + timedelta(minutes=30))
        self.editing_reminder_id = None
        self.add_button.configure(text="Add Reminder")

    def _status_key(self, raw_status: str) -> str:
        value = raw_status.strip().lower()
        if value == "pending":
            return "queued"
        if value == "failed":
            return "error"
        return value

    def _status_pill_text(self, status: str) -> str:
        if status == "sent":
            return "[SENT]"
        if status == "queued":
            return "[QUEUED]"
        return "[ERROR!]"

    def _refresh_table(self) -> None:
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        reminders = list_recent_reminders(self.db_path)
        self.reminder_cache = {}
        query = self.search_var.get().strip().lower()

        display_index = 0
        for reminder in reminders:
            if reminder.id is None:
                continue

            status_key = self._status_key(reminder.status)
            searchable_text = " ".join(
                [
                    reminder.title,
                    reminder.notes,
                    ",".join(reminder.channels),
                    status_key,
                    reminder.email_to or "",
                    reminder.phone_to or "",
                ]
            ).lower()

            if query and query not in searchable_text:
                continue

            self.reminder_cache[reminder.id] = reminder
            updated_at = reminder.updated_at or reminder.created_at or reminder.due_at
            row_tag = "row_even" if display_index % 2 == 0 else "row_odd"
            self.tree.insert(
                "",
                tk.END,
                iid=str(reminder.id),
                values=(
                    reminder.id,
                    reminder.title,
                    reminder.due_at.strftime(DISPLAY_DATETIME_FMT),
                    ",".join(reminder.channels),
                    self._status_pill_text(status_key),
                    updated_at.strftime(DISPLAY_DATETIME_FMT),
                    "",
                ),
                tags=(row_tag,),
            )
            display_index += 1

        self.hover_item_id = None

    def _set_actions_text(self, item_id: str, text: str) -> None:
        values = list(self.tree.item(item_id, "values"))
        if len(values) < 7:
            return
        values[6] = text
        self.tree.item(item_id, values=values)

    def _on_tree_motion(self, event: tk.Event) -> None:
        item_id = self.tree.identify_row(event.y)
        if item_id == self.hover_item_id:
            return

        if self.hover_item_id and self.tree.exists(self.hover_item_id):
            self._set_actions_text(self.hover_item_id, "")

        self.hover_item_id = item_id if item_id else None
        if self.hover_item_id:
            self._set_actions_text(self.hover_item_id, "edit | del | +10m")

    def _on_tree_leave(self, _event: tk.Event) -> None:
        if self.hover_item_id and self.tree.exists(self.hover_item_id):
            self._set_actions_text(self.hover_item_id, "")
        self.hover_item_id = None

    def _row_reminder_id(self, item_id: str) -> int | None:
        values = self.tree.item(item_id, "values")
        if not values:
            return None
        try:
            return int(values[0])
        except (TypeError, ValueError):
            return None

    def _on_tree_click(self, event: tk.Event) -> str | None:
        if self.tree.identify("region", event.x, event.y) == "heading":
            return "break"

        item_id = self.tree.identify_row(event.y)
        if not item_id:
            return None

        column_id = self.tree.identify_column(event.x)
        if column_id != "#7":
            return None

        bbox = self.tree.bbox(item_id, column=column_id)
        if not bbox:
            return "break"

        reminder_id = self._row_reminder_id(item_id)
        if reminder_id is None:
            return "break"

        x, _y, width, _height = bbox
        rel_x = max(0, event.x - x)
        slice_width = max(1, width // 3)

        if rel_x < slice_width:
            self._begin_edit(reminder_id)
        elif rel_x < slice_width * 2:
            self._delete_by_id(reminder_id)
        else:
            self._snooze_by_id(reminder_id)

        return "break"

    def _on_tree_double_click(self, event: tk.Event) -> str | None:
        item_id = self.tree.identify_row(event.y)
        if not item_id:
            return None

        if self.tree.identify_column(event.x) == "#7":
            return "break"

        reminder_id = self._row_reminder_id(item_id)
        if reminder_id is None:
            return None

        self._begin_edit(reminder_id)
        return "break"

    def _on_delete_key(self, _event: tk.Event) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        reminder_id = self._row_reminder_id(selected[0])
        if reminder_id is not None:
            self._delete_by_id(reminder_id)

    def _begin_edit(self, reminder_id: int) -> None:
        reminder = self.reminder_cache.get(reminder_id)
        if reminder is None:
            reminder = get_reminder_by_id(self.db_path, reminder_id)
        if reminder is None:
            messagebox.showerror("Missing Reminder", "Could not find the selected reminder.")
            self._refresh_table()
            return

        self.editing_reminder_id = reminder_id
        self.title_var.set(reminder.title)
        self.notes_text.delete("1.0", tk.END)
        self.notes_text.insert("1.0", reminder.notes)
        self.email_to_var.set(reminder.email_to or "")
        self.phone_to_var.set(reminder.phone_to or "")
        self._set_due_datetime(reminder.due_at)
        self._set_channels(reminder.channels)
        self.add_button.configure(text="Save Reminder")

    def _delete_by_id(self, reminder_id: int) -> None:
        confirmed = messagebox.askyesno(
            "Delete Reminder",
            "Delete this reminder? This cannot be undone.",
        )
        if not confirmed:
            return

        deleted = delete_reminder(self.db_path, reminder_id)
        if not deleted:
            messagebox.showerror("Delete Failed", "The reminder no longer exists.")
            self._refresh_table()
            return

        if self.editing_reminder_id == reminder_id:
            self._reset_form()

        self._refresh_table()

    def _snooze_by_id(self, reminder_id: int) -> None:
        new_due = snooze_reminder(self.db_path, reminder_id, minutes=10)
        if new_due is None:
            messagebox.showerror("Snooze Failed", "The reminder no longer exists.")
            self._refresh_table()
            return

        self._refresh_table()

    def _poll_due_reminders(self) -> None:
        now = datetime.now()
        due_reminders = get_due_pending_reminders(self.db_path, now)

        table_needs_refresh = False
        for reminder in due_reminders:
            succeeded, error = send_reminder(reminder, popup_callback=messagebox.showinfo)
            if reminder.id is None:
                continue
            if succeeded:
                mark_reminder_sent(self.db_path, reminder.id)
            else:
                mark_reminder_failed(self.db_path, reminder.id, error or "Unknown error")
            table_needs_refresh = True

        if table_needs_refresh:
            self._refresh_table()

        self.after(5000, self._poll_due_reminders)
