"""
RAG Auto-DC — Control Panel GUI
A premium dark-mode desktop app with multi-game profile management,
visual screen calibration, and one-click watcher launch.
"""

import customtkinter as ctk
import pyautogui
import cv2
import numpy as np
from PIL import Image, ImageTk, ImageGrab
import tkinter as tk
from tkinter import filedialog, messagebox
import json
import os
import subprocess
import sys
import threading
import time

# ── Paths ──────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
CONFIG_PATH = os.path.join(PROJECT_DIR, "config.json")
TEMPLATES_DIR = os.path.join(PROJECT_DIR, "templates")
os.makedirs(TEMPLATES_DIR, exist_ok=True)

# ── Colours & Fonts ────────────────────────────────────────────
BG_DARK      = "#0d1117"
SIDEBAR_BG   = "#161b22"
CARD_BG      = "#1c2333"
ACCENT       = "#58a6ff"
ACCENT_HOVER = "#79c0ff"
GREEN        = "#3fb950"
RED          = "#f85149"
YELLOW       = "#d29922"
TEXT_PRIMARY  = "#e6edf3"
TEXT_MUTED    = "#8b949e"

PERSONAS = ["sage", "grumpy", "bard", "tactician"]
PERSONA_ICONS = {
    "sage":      "🧙",
    "grumpy":    "😤",
    "bard":      "🎶",
    "tactician": "🎯",
}

# ── Config helpers ─────────────────────────────────────────────
DEFAULT_CONFIG = {
    "active_profile": None,
    "streamerbot_url": "http://localhost:8080/execute",
    "backend_url": "http://localhost:8000",
    "profiles": {},
}

def load_config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r") as f:
            cfg = json.load(f)
        # Ensure keys exist
        for k, v in DEFAULT_CONFIG.items():
            cfg.setdefault(k, v)
        return cfg
    return dict(DEFAULT_CONFIG)

def save_config(cfg):
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=4)


# ═══════════════════════════════════════════════════════════════
#  Snipping Tool  – full-screen region selector
# ═══════════════════════════════════════════════════════════════
class SnippingTool:
    def __init__(self, master, callback, capture_template=False):
        self.master = master
        self.callback = callback
        self.capture_template = capture_template

        # Take a screenshot BEFORE showing the overlay
        self.bg_image = ImageGrab.grab()

        # Handle DPI scaling: resize screenshot to match logical screen size
        # so that canvas mouse coordinates map correctly to image pixels
        screen_w = master.winfo_screenwidth()
        screen_h = master.winfo_screenheight()
        if self.bg_image.size != (screen_w, screen_h):
            self.bg_image = self.bg_image.resize((screen_w, screen_h), Image.LANCZOS)

        self.overlay = tk.Toplevel(master)
        self.overlay.attributes("-fullscreen", True)
        self.overlay.attributes("-topmost", True)
        self.overlay.config(cursor="cross")

        # Display the frozen screenshot as the overlay background
        self.tk_bg = ImageTk.PhotoImage(self.bg_image)
        self.canvas = tk.Canvas(self.overlay, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_bg)

        # Semi-transparent tint
        self.canvas.create_rectangle(
            0, 0,
            self.overlay.winfo_screenwidth(),
            self.overlay.winfo_screenheight(),
            fill="black", stipple="gray25",
        )

        # Instruction text
        self.canvas.create_text(
            self.overlay.winfo_screenwidth() // 2, 30,
            text="✂  Draw a box around the DEATH text, then release",
            fill="#58a6ff", font=("Segoe UI", 16, "bold"),
        )

        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.overlay.bind("<Escape>", lambda e: self._cancel())

        self.sx = self.sy = 0
        self.rect_id = None

        # Delay activation until the window is fully mapped by the OS
        self.overlay.after(50, self._activate)

    def _activate(self):
        """Force focus after the overlay is mapped — no grab needed (fullscreen+topmost)."""
        self.overlay.lift()
        self.overlay.focus_force()

    def _press(self, e):
        self.sx, self.sy = e.x, e.y
        self.rect_id = self.canvas.create_rectangle(
            self.sx, self.sy, self.sx, self.sy,
            outline="#f85149", width=3, dash=(6, 4),
        )

    def _drag(self, e):
        self.canvas.coords(self.rect_id, self.sx, self.sy, e.x, e.y)

    def _release(self, e):
        x1, y1 = min(self.sx, e.x), min(self.sy, e.y)
        x2, y2 = max(self.sx, e.x), max(self.sy, e.y)
        w, h = x2 - x1, y2 - y1

        if w < 10 or h < 10:
            self._cancel()
            return

        region = [x1, y1, w, h]

        # If capturing a template, crop and save
        template_path = None
        if self.capture_template:
            crop = self.bg_image.crop((x1, y1, x2, y2))
            template_path = os.path.join(TEMPLATES_DIR, f"template_{int(time.time())}.png")
            crop.save(template_path)

        self.overlay.destroy()
        self.callback(region, template_path)

    def _cancel(self):
        self.overlay.destroy()
        self.callback(None, None)


# ═══════════════════════════════════════════════════════════════
#  Main Application
# ═══════════════════════════════════════════════════════════════
class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("RAG Auto-DC  ·  Control Panel")
        self.geometry("960x640")
        self.minsize(800, 550)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.cfg = load_config()
        self.watcher_proc = None  # subprocess handle

        # ── Grid ───────────────────────────────────────────────
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_main_area()
        self._show_dashboard()

    # ──────────────────────────────────────────────────────────
    #  Sidebar
    # ──────────────────────────────────────────────────────────
    def _build_sidebar(self):
        sb = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=SIDEBAR_BG)
        sb.grid(row=0, column=0, sticky="nsew")
        sb.grid_propagate(False)

        # Logo
        ctk.CTkLabel(
            sb, text="⚔  RAG Auto-DC",
            font=ctk.CTkFont(size=18, weight="bold"), text_color=ACCENT,
        ).pack(pady=(24, 4))
        ctk.CTkLabel(
            sb, text="Game Death Counter + AI",
            font=ctk.CTkFont(size=11), text_color=TEXT_MUTED,
        ).pack(pady=(0, 20))

        for label, cmd in [
            ("📊  Dashboard",       self._show_dashboard),
            ("🎮  Game Profiles",   self._show_profiles),
            ("🔬  Calibrate",       self._start_calibration),
            ("📚  Manage Lore",     self._show_lore),
        ]:
            ctk.CTkButton(
                sb, text=label, command=cmd,
                fg_color="transparent", hover_color="#30363d",
                anchor="w", height=38, corner_radius=8,
            ).pack(fill="x", padx=12, pady=3)

        # Spacer
        ctk.CTkLabel(sb, text="").pack(expand=True)

        # Launch button pinned to bottom
        self.btn_launch = ctk.CTkButton(
            sb, text="▶  Launch Watcher", fg_color=GREEN,
            hover_color="#2ea043", height=42,
            command=self._toggle_watcher,
        )
        self.btn_launch.pack(fill="x", padx=12, pady=(0, 16))

    # ──────────────────────────────────────────────────────────
    #  Main content container
    # ──────────────────────────────────────────────────────────
    def _build_main_area(self):
        self.main = ctk.CTkFrame(self, fg_color="transparent")
        self.main.grid(row=0, column=1, sticky="nsew", padx=16, pady=16)
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(1, weight=1)

    def _clear_main(self):
        for w in self.main.winfo_children():
            w.destroy()

    # ──────────────────────────────────────────────────────────
    #  PAGE: Dashboard
    # ──────────────────────────────────────────────────────────
    def _show_dashboard(self):
        self._clear_main()

        ctk.CTkLabel(
            self.main, text="System Dashboard",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 12))

        cards = ctk.CTkFrame(self.main, fg_color="transparent")
        cards.grid(row=1, column=0, sticky="nsew")
        cards.grid_columnconfigure((0, 1, 2), weight=1)

        ap = self.cfg.get("active_profile")
        profile = self.cfg["profiles"].get(ap, {}) if ap else {}

        # Card: Active Game
        self._card(cards, 0, "🎮  Active Game",
                   profile.get("game_name", "— none —"),
                   ACCENT)

        # Card: Deaths
        self._card(cards, 1, "💀  Deaths",
                   str(profile.get("death_count", 0)),
                   RED)

        # Card: Persona
        p = profile.get("persona", "sage")
        self._card(cards, 2, "🧠  Persona",
                   f"{PERSONA_ICONS.get(p, '')}  {p.title()}",
                   YELLOW)

        # Region preview
        region = profile.get("region")
        if region and all(v > 0 for v in region):
            info = f"x={region[0]}  y={region[1]}  w={region[2]}  h={region[3]}"
        else:
            info = "Not calibrated  —  click 🔬 Calibrate"
        ctk.CTkLabel(
            self.main, text=f"📐  Monitor Region:  {info}",
            font=ctk.CTkFont(size=13), text_color=TEXT_MUTED,
        ).grid(row=2, column=0, sticky="w", pady=(16, 0))

        # Template preview
        tmpl = profile.get("template_image")
        if tmpl and os.path.exists(tmpl):
            ctk.CTkLabel(
                self.main, text="📸  Death Template Preview:",
                font=ctk.CTkFont(size=13), text_color=TEXT_MUTED,
            ).grid(row=3, column=0, sticky="w", pady=(10, 4))
            img = Image.open(tmpl).resize((300, 80), Image.LANCZOS)
            self._tmpl_photo = ctk.CTkImage(light_image=img, dark_image=img, size=(300, 80))
            ctk.CTkLabel(self.main, image=self._tmpl_photo, text="").grid(
                row=4, column=0, sticky="w",
            )

    def _card(self, parent, col, title, value, color):
        f = ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=12, height=110)
        f.grid(row=0, column=col, sticky="nsew", padx=6, pady=6)
        f.grid_propagate(False)
        ctk.CTkLabel(f, text=title, text_color=TEXT_MUTED,
                     font=ctk.CTkFont(size=12)).pack(anchor="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(f, text=value, text_color=color,
                     font=ctk.CTkFont(size=22, weight="bold")).pack(anchor="w", padx=16)

    # ──────────────────────────────────────────────────────────
    #  PAGE: Game Profiles
    # ──────────────────────────────────────────────────────────
    def _show_profiles(self):
        self._clear_main()

        # Header row
        hdr = ctk.CTkFrame(self.main, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            hdr, text="Game Profiles",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            hdr, text="＋  New Profile", width=140,
            fg_color=GREEN, hover_color="#2ea043",
            command=self._new_profile_dialog,
        ).grid(row=0, column=1, sticky="e")

        # Scrollable list
        scroll = ctk.CTkScrollableFrame(self.main, fg_color="transparent")
        scroll.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        scroll.grid_columnconfigure(0, weight=1)

        active = self.cfg.get("active_profile")

        for i, (pid, prof) in enumerate(self.cfg["profiles"].items()):
            is_active = pid == active
            border_col = GREEN if is_active else CARD_BG

            row = ctk.CTkFrame(scroll, fg_color=CARD_BG, corner_radius=10,
                               border_width=2, border_color=border_col)
            row.grid(row=i, column=0, sticky="ew", pady=4)
            row.grid_columnconfigure(1, weight=1)

            # Game name
            badge = "✅ " if is_active else ""
            ctk.CTkLabel(
                row, text=f"{badge}{prof['game_name']}",
                font=ctk.CTkFont(size=15, weight="bold"),
            ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(10, 2))

            # Info line
            p = prof.get("persona", "sage")
            kw = ", ".join(prof.get("death_keywords", []))
            info_text = (
                f"{PERSONA_ICONS.get(p, '')} {p.title()}   ·   "
                f"💀 {prof.get('death_count', 0)} deaths   ·   "
                f"Keywords: {kw}"
            )
            ctk.CTkLabel(
                row, text=info_text, text_color=TEXT_MUTED,
                font=ctk.CTkFont(size=12),
            ).grid(row=1, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 4))

            # Buttons
            btn_frame = ctk.CTkFrame(row, fg_color="transparent")
            btn_frame.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 10))

            if not is_active:
                ctk.CTkButton(
                    btn_frame, text="Set Active", width=90,
                    fg_color=ACCENT, hover_color=ACCENT_HOVER,
                    command=lambda p=pid: self._set_active(p),
                ).pack(side="left", padx=4)

            ctk.CTkButton(
                btn_frame, text="Edit", width=70,
                fg_color="#30363d", hover_color="#484f58",
                command=lambda p=pid: self._edit_profile_dialog(p),
            ).pack(side="left", padx=4)

            ctk.CTkButton(
                btn_frame, text="Reset Deaths", width=110,
                fg_color="#30363d", hover_color="#484f58",
                command=lambda p=pid: self._reset_deaths(p),
            ).pack(side="left", padx=4)

            ctk.CTkButton(
                btn_frame, text="Delete", width=70,
                fg_color=RED, hover_color="#da3633",
                command=lambda p=pid: self._delete_profile(p),
            ).pack(side="right", padx=4)

    def _set_active(self, pid):
        self.cfg["active_profile"] = pid
        save_config(self.cfg)
        self._show_profiles()

    def _reset_deaths(self, pid):
        self.cfg["profiles"][pid]["death_count"] = 0
        save_config(self.cfg)
        self._show_profiles()

    def _delete_profile(self, pid):
        if not messagebox.askyesno("Delete Profile",
                                   f"Delete '{self.cfg['profiles'][pid]['game_name']}'?"):
            return
        del self.cfg["profiles"][pid]
        if self.cfg.get("active_profile") == pid:
            remaining = list(self.cfg["profiles"].keys())
            self.cfg["active_profile"] = remaining[0] if remaining else None
        save_config(self.cfg)
        self._show_profiles()

    # ── Profile editor dialog ─────────────────────────────────
    def _new_profile_dialog(self):
        self._profile_dialog(pid=None)

    def _edit_profile_dialog(self, pid):
        self._profile_dialog(pid=pid)

    def _profile_dialog(self, pid=None):
        existing = self.cfg["profiles"].get(pid, {}) if pid else {}
        is_new = pid is None

        win = ctk.CTkToplevel(self)
        win.title("New Profile" if is_new else "Edit Profile")
        win.geometry("480x520")
        win.transient(self)
        win.attributes("-topmost", True)

        pad = {"padx": 20, "pady": (6, 0), "sticky": "w"}

        # Game name
        ctk.CTkLabel(win, text="Game Name *", text_color=TEXT_MUTED).grid(row=0, column=0, **pad)
        ent_name = ctk.CTkEntry(win, width=300, placeholder_text="e.g. Elden Ring")
        ent_name.grid(row=1, column=0, padx=20, sticky="ew")
        ent_name.insert(0, existing.get("game_name", ""))

        # Persona
        ctk.CTkLabel(win, text="AI Persona", text_color=TEXT_MUTED).grid(row=2, column=0, **pad)
        persona_var = ctk.StringVar(value=existing.get("persona", "sage"))
        ctk.CTkOptionMenu(
            win, values=PERSONAS, variable=persona_var, width=200,
        ).grid(row=3, column=0, padx=20, sticky="w")

        # Death keywords
        ctk.CTkLabel(win, text="Death Keywords (comma-separated)",
                     text_color=TEXT_MUTED).grid(row=4, column=0, **pad)
        ent_kw = ctk.CTkEntry(win, width=300,
                              placeholder_text="YOU DIED, GAME OVER")
        ent_kw.grid(row=5, column=0, padx=20, sticky="ew")
        ent_kw.insert(0, ", ".join(existing.get("death_keywords", ["YOU DIED"])))

        # Cooldown
        ctk.CTkLabel(win, text="Cooldown (seconds between detections)",
                     text_color=TEXT_MUTED).grid(row=6, column=0, **pad)
        ent_cd = ctk.CTkEntry(win, width=100, placeholder_text="10")
        ent_cd.grid(row=7, column=0, padx=20, sticky="w")
        ent_cd.insert(0, str(existing.get("cooldown", 10)))

        # Region display
        region_var = tk.StringVar(value=str(existing.get("region", [0, 0, 100, 100])))
        ctk.CTkLabel(win, text="Detection Region", text_color=TEXT_MUTED).grid(row=8, column=0, **pad)
        region_frame = ctk.CTkFrame(win, fg_color="transparent")
        region_frame.grid(row=9, column=0, padx=20, sticky="ew")
        ctk.CTkLabel(region_frame, textvariable=region_var,
                     font=ctk.CTkFont(size=12)).pack(side="left")
        ctk.CTkButton(region_frame, text="Select Region", width=120,
                      command=lambda: self._snip_for_dialog(win, region_var, tmpl_var, False),
                      ).pack(side="right", padx=8)

        # Template
        tmpl_var = tk.StringVar(value=existing.get("template_image", "") or "")
        ctk.CTkLabel(win, text="Death-Screen Template (optional)",
                     text_color=TEXT_MUTED).grid(row=10, column=0, **pad)
        tmpl_frame = ctk.CTkFrame(win, fg_color="transparent")
        tmpl_frame.grid(row=11, column=0, padx=20, sticky="ew")
        ctk.CTkLabel(tmpl_frame, textvariable=tmpl_var,
                     font=ctk.CTkFont(size=11), wraplength=260).pack(side="left")
        ctk.CTkButton(tmpl_frame, text="Capture Template", width=140,
                      fg_color=YELLOW, hover_color="#e3b341", text_color="black",
                      command=lambda: self._snip_for_dialog(win, region_var, tmpl_var, True),
                      ).pack(side="right", padx=8)

        # Save / Cancel
        btn_row = ctk.CTkFrame(win, fg_color="transparent")
        btn_row.grid(row=12, column=0, padx=20, pady=20, sticky="ew")

        def _save():
            name = ent_name.get().strip()
            if not name:
                messagebox.showwarning("Missing Info", "Game Name is required.")
                return

            slug = name.lower().replace(" ", "_").replace(":", "")
            keywords = [k.strip() for k in ent_kw.get().split(",") if k.strip()]
            try:
                cooldown = int(ent_cd.get())
            except ValueError:
                cooldown = 10
            try:
                region = json.loads(region_var.get())
            except (json.JSONDecodeError, ValueError):
                region = [0, 0, 100, 100]

            profile = {
                "game_name": name,
                "region": region,
                "persona": persona_var.get(),
                "death_keywords": keywords or ["YOU DIED"],
                "death_count": existing.get("death_count", 0),
                "cooldown": cooldown,
                "template_image": tmpl_var.get() or None,
            }

            # If editing, remove old key if slug changed
            if pid and pid != slug and pid in self.cfg["profiles"]:
                del self.cfg["profiles"][pid]
                if self.cfg.get("active_profile") == pid:
                    self.cfg["active_profile"] = slug

            self.cfg["profiles"][slug] = profile
            if not self.cfg.get("active_profile"):
                self.cfg["active_profile"] = slug
            save_config(self.cfg)
            win.destroy()
            self._show_profiles()

        ctk.CTkButton(btn_row, text="Save", fg_color=GREEN,
                      hover_color="#2ea043", width=120,
                      command=_save).pack(side="left", padx=4)
        ctk.CTkButton(btn_row, text="Cancel",
                      fg_color="#30363d", hover_color="#484f58", width=100,
                      command=win.destroy).pack(side="left", padx=4)

    def _snip_for_dialog(self, dialog_win, region_var, tmpl_var, capture_template):
        """Hide both windows, run snipping tool, restore."""
        dialog_win.withdraw()
        self.withdraw()
        self.after(500, lambda: self._launch_snip(
            dialog_win, region_var, tmpl_var, capture_template
        ))

    def _launch_snip(self, dialog_win, region_var, tmpl_var, capture_template):
        """Create the SnippingTool and keep a reference to prevent GC."""
        self._snip_tool = SnippingTool(
            self,
            lambda region, tmpl: self._snip_done(
                dialog_win, region_var, tmpl_var, region, tmpl, capture_template
            ),
            capture_template=capture_template,
        )

    def _snip_done(self, dialog_win, region_var, tmpl_var, region, tmpl,
                   capture_template=False):
        self.deiconify()
        dialog_win.deiconify()
        dialog_win.lift()
        dialog_win.attributes("-topmost", True)
        dialog_win.focus_force()
        if region and not capture_template:
            region_var.set(str(region))
        if tmpl:
            tmpl_var.set(tmpl)
        self._snip_tool = None  # Release reference

    # ──────────────────────────────────────────────────────────
    #  PAGE: Calibrate (quick shortcut)
    # ──────────────────────────────────────────────────────────
    def _start_calibration(self):
        ap = self.cfg.get("active_profile")
        if not ap or ap not in self.cfg["profiles"]:
            messagebox.showwarning("No Profile",
                                   "Create a Game Profile first (🎮 Game Profiles).")
            return

        self.withdraw()  # withdraw (not iconify) so child Toplevel isn't hidden
        self.after(500, self._launch_calibration_snip)

    def _launch_calibration_snip(self):
        """Create the SnippingTool for calibration and keep a reference."""
        self._snip_tool = SnippingTool(
            self, self._calibration_done, capture_template=True,
        )

    def _calibration_done(self, region, tmpl):
        self.deiconify()
        self._snip_tool = None  # Release reference
        if not region:
            return
        ap = self.cfg["active_profile"]
        self.cfg["profiles"][ap]["region"] = region
        if tmpl:
            self.cfg["profiles"][ap]["template_image"] = tmpl
        save_config(self.cfg)
        self._show_dashboard()

    # ──────────────────────────────────────────────────────────
    #  PAGE: Manage Lore
    # ──────────────────────────────────────────────────────────
    def _show_lore(self):
        self._clear_main()

        ctk.CTkLabel(
            self.main, text="Knowledge Base (Lore Files)",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))

        knowledge_dir = os.path.join(PROJECT_DIR, "backend", "knowledge")
        os.makedirs(knowledge_dir, exist_ok=True)

        files = [f for f in os.listdir(knowledge_dir)
                 if f.endswith((".txt", ".md"))]

        scroll = ctk.CTkScrollableFrame(self.main, fg_color="transparent")
        scroll.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        scroll.grid_columnconfigure(0, weight=1)

        if not files:
            ctk.CTkLabel(
                scroll, text="No lore files yet.  Add .txt files to:\n"
                             f"{knowledge_dir}",
                text_color=TEXT_MUTED, justify="left",
            ).grid(row=0, column=0, sticky="w", padx=12, pady=20)
        else:
            for i, fname in enumerate(sorted(files)):
                fpath = os.path.join(knowledge_dir, fname)
                size_kb = os.path.getsize(fpath) / 1024

                row = ctk.CTkFrame(scroll, fg_color=CARD_BG, corner_radius=8)
                row.grid(row=i, column=0, sticky="ew", pady=3)
                row.grid_columnconfigure(0, weight=1)

                ctk.CTkLabel(row, text=f"📄  {fname}",
                             font=ctk.CTkFont(size=13)).grid(
                    row=0, column=0, sticky="w", padx=12, pady=8)
                ctk.CTkLabel(row, text=f"{size_kb:.1f} KB",
                             text_color=TEXT_MUTED,
                             font=ctk.CTkFont(size=11)).grid(
                    row=0, column=1, padx=12)

        # Add file button
        ctk.CTkButton(
            self.main, text="＋  Add Lore File", width=160,
            fg_color=ACCENT, hover_color=ACCENT_HOVER,
            command=lambda: self._add_lore_file(knowledge_dir),
        ).grid(row=2, column=0, sticky="w", pady=12)

    def _add_lore_file(self, dest_dir):
        paths = filedialog.askopenfilenames(
            title="Select Lore / Guide Files",
            filetypes=[("Text files", "*.txt *.md"), ("All files", "*.*")],
        )
        if not paths:
            return
        import shutil
        for p in paths:
            shutil.copy2(p, dest_dir)
        self._show_lore()

    # ──────────────────────────────────────────────────────────
    #  Watcher launch / stop
    # ──────────────────────────────────────────────────────────
    def _toggle_watcher(self):
        if self.watcher_proc and self.watcher_proc.poll() is None:
            # Kill the entire process tree (CREATE_NEW_CONSOLE needs taskkill)
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(self.watcher_proc.pid)],
                    capture_output=True,
                )
            except Exception:
                try:
                    self.watcher_proc.kill()
                except Exception:
                    pass
            self.watcher_proc = None
            self.btn_launch.configure(text="▶  Launch Watcher", fg_color=GREEN)
            return

        ap = self.cfg.get("active_profile")
        if not ap or ap not in self.cfg["profiles"]:
            messagebox.showwarning("No Profile",
                                   "Create and activate a Game Profile first.")
            return

        watcher_script = os.path.join(PROJECT_DIR, "watcher", "death_detector.py")
        if not os.path.exists(watcher_script):
            messagebox.showerror("Missing File", f"Cannot find:\n{watcher_script}")
            return

        self.watcher_proc = subprocess.Popen(
            [sys.executable, watcher_script],
            cwd=os.path.join(PROJECT_DIR, "watcher"),
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
        self.btn_launch.configure(text="⏹  Stop Watcher", fg_color=RED)


# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    app = App()
    app.mainloop()
