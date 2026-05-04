"""
Ticket Manager -- local Tkinter GUI for live ticket management.

Usage:  python -m tools.ticket_manager
"""

import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import os
import sys
from datetime import datetime

DB_PATH = os.getenv("DB_PATH", "bot.db")


class TicketManagerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Ticket Manager")
        self.root.geometry("900x600")
        self.root.minsize(700, 400)

        self._build_toolbar()
        self._build_table()
        self._build_details()
        self._build_statusbar()

        self.refresh()
        self.root.after(10000, self._auto_refresh)

    def _build_toolbar(self):
        toolbar = ttk.Frame(self.root, padding=5)
        toolbar.pack(fill=tk.X)

        ttk.Label(toolbar, text="Filter:").pack(side=tk.LEFT, padx=(0, 5))
        self.filter_var = tk.StringVar(value="all")
        for text, val in [("All", "all"), ("Open", "open"), ("Closed", "closed")]:
            ttk.Radiobutton(
                toolbar, text=text, variable=self.filter_var,
                value=val, command=self.refresh
            ).pack(side=tk.LEFT, padx=2)

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(
            side=tk.LEFT, padx=10, fill=tk.Y
        )
        ttk.Label(toolbar, text="Search:").pack(side=tk.LEFT, padx=(0, 5))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        ttk.Entry(toolbar, textvariable=self.search_var, width=20).pack(
            side=tk.LEFT, padx=2
        )

        ttk.Button(toolbar, text="Refresh", command=self.refresh).pack(
            side=tk.RIGHT, padx=5
        )
        ttk.Button(toolbar, text="Close Selected", command=self._close_selected).pack(
            side=tk.RIGHT, padx=5
        )
        ttk.Button(toolbar, text="Reopen Selected", command=self._reopen_selected).pack(
            side=tk.RIGHT, padx=5
        )

    def _build_table(self):
        cols = ("ticket", "user_id", "channel_id", "status", "created", "closed")
        self.tree = ttk.Treeview(
            self.root, columns=cols, show="headings", selectmode="extended"
        )
        for col, w in zip(cols, [80, 150, 150, 80, 160, 160]):
            self.tree.heading(col, text=col.replace("_", " ").title())
            self.tree.column(col, width=w, anchor=tk.CENTER)

        scroll = ttk.Scrollbar(self.root, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=(5, 0))
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

    def _build_details(self):
        frame = ttk.LabelFrame(self.root, text="Ticket Details", padding=10)
        frame.pack(fill=tk.X, padx=5, pady=5)
        self.detail_text = tk.Text(frame, height=3, wrap=tk.WORD, state=tk.DISABLED)
        self.detail_text.pack(fill=tk.X)

    def _build_statusbar(self):
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(
            self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W
        ).pack(fill=tk.X, side=tk.BOTTOM)

    def _get_db(self) -> sqlite3.Connection:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    def refresh(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        try:
            conn = self._get_db()
            query = "SELECT * FROM tickets"
            params = []
            conds = []

            filt = self.filter_var.get()
            if filt != "all":
                conds.append("status = ?")
                params.append(filt)

            search = self.search_var.get().strip()
            if search:
                conds.append(
                    "(ticket_number LIKE ? OR CAST(user_id AS TEXT) LIKE ?)"
                )
                params.extend([f"%{search}%", f"%{search}%"])

            if conds:
                query += " WHERE " + " AND ".join(conds)
            query += " ORDER BY id DESC"

            rows = conn.execute(query, params).fetchall()
            conn.close()

            open_n = sum(1 for r in rows if r["status"] == "open")
            for row in rows:
                tag = "open" if row["status"] == "open" else "closed"
                self.tree.insert("", tk.END, iid=str(row["id"]), values=(
                    row["ticket_number"], row["user_id"], row["channel_id"],
                    row["status"], row["created_at"] or "", row["closed_at"] or "",
                ), tags=(tag,))

            self.tree.tag_configure("open", background="#d4edda")
            self.tree.tag_configure("closed", background="#f8d7da")
            now = datetime.now().strftime("%H:%M:%S")
            self.status_var.set(
                f"Total: {len(rows)} | Open: {open_n} | "
                f"Closed: {len(rows) - open_n} | Refreshed: {now}"
            )
        except Exception as e:
            self.status_var.set(f"Error: {e}")

    def _on_select(self, event):
        self.detail_text.config(state=tk.NORMAL)
        self.detail_text.delete("1.0", tk.END)
        sel = self.tree.selection()
        if sel:
            v = self.tree.item(sel[0])["values"]
            self.detail_text.insert("1.0",
                f"Ticket #{v[0]}  |  User: {v[1]}  |  Channel: {v[2]}\n"
                f"Status: {v[3]}  |  Created: {v[4]}  |  Closed: {v[5]}"
            )
        self.detail_text.config(state=tk.DISABLED)

    def _close_selected(self):
        sel = self.tree.selection()
        if not sel:
            return messagebox.showinfo("Info", "Select ticket(s) to close.")
        if not messagebox.askyesno("Confirm", f"Close {len(sel)} ticket(s)?"):
            return
        conn = self._get_db()
        for iid in sel:
            conn.execute(
                "UPDATE tickets SET status='closed', closed_at=CURRENT_TIMESTAMP "
                "WHERE id=? AND status='open'", (int(iid),)
            )
        conn.commit()
        conn.close()
        self.refresh()

    def _reopen_selected(self):
        sel = self.tree.selection()
        if not sel:
            return messagebox.showinfo("Info", "Select ticket(s) to reopen.")
        if not messagebox.askyesno("Confirm", f"Reopen {len(sel)} ticket(s)?"):
            return
        conn = self._get_db()
        for iid in sel:
            conn.execute(
                "UPDATE tickets SET status='open', closed_at=NULL "
                "WHERE id=? AND status='closed'", (int(iid),)
            )
        conn.commit()
        conn.close()
        self.refresh()

    def _auto_refresh(self):
        self.refresh()
        self.root.after(10000, self._auto_refresh)


def main():
    if not os.path.exists(DB_PATH):
        print(f"DB not found at '{DB_PATH}'. Run a bot first or set DB_PATH.")
        sys.exit(1)
    root = tk.Tk()
    TicketManagerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
