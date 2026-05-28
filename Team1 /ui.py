import tkinter as tk
from tkinter import ttk, messagebox
from collections import defaultdict
from datetime import datetime

from session import load_session, get_active_run, append_to_session, append_to_run
from detector import check_suspicious


REFRESH_MS   = 1000   # how often live counters auto-refresh (ms)
HISTORY_ROWS = 50     # max rows kept in the decision table


class TicketScannerUI:

    def __init__(self, df, rules_config=None):
        self.df           = df
        self.rules_config = rules_config
        self.session_log  = []   # in-memory log for this UI session

        self.root = tk.Tk()
        self.root.title("Ticket Scanner — Live View")
        self.root.resizable(True, True)
        self._build(self.root)
        self._refresh_counters()

    # ------------------------------------------------------------------ #
    #  Layout                                                              #
    # ------------------------------------------------------------------ #

    def _build(self, root):
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        # ── Top: scan input ──────────────────────────────────────────── #
        top = tk.Frame(root, padx=10, pady=8)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(1, weight=1)

        tk.Label(top, text="Ticket code:", font=("Helvetica", 12)).grid(
            row=0, column=0, sticky="w", padx=(0, 6))

        self.code_var = tk.StringVar()
        self.entry = tk.Entry(top, textvariable=self.code_var,
                              font=("Helvetica", 14), width=20)
        self.entry.grid(row=0, column=1, sticky="ew")
        self.entry.bind("<Return>", lambda _: self._on_scan())
        self.entry.focus()

        self.scan_btn = tk.Button(top, text="Scan", width=8,
                                  command=self._on_scan,
                                  bg="#2d7d46", fg="white",
                                  font=("Helvetica", 12, "bold"))
        self.scan_btn.grid(row=0, column=2, padx=(8, 0))

        # ── Last decision banner ─────────────────────────────────────── #
        self.banner_var = tk.StringVar(value="Awaiting first scan…")
        self.banner = tk.Label(root, textvariable=self.banner_var,
                               font=("Helvetica", 15, "bold"),
                               anchor="center", pady=6)
        self.banner.grid(row=1, column=0, sticky="ew", padx=10)

        # ── Middle: counters + warnings side by side ─────────────────── #
        mid = tk.Frame(root, padx=10)
        mid.grid(row=2, column=0, sticky="ew")
        mid.columnconfigure(0, weight=1)
        mid.columnconfigure(1, weight=1)

        # counters
        ctr_frame = tk.LabelFrame(mid, text="Live Counters", padx=8, pady=6)
        ctr_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        self.ctr_vars = {}
        for label in ("Total", "Accepted", "Rejected", "Unique codes"):
            row_f = tk.Frame(ctr_frame)
            row_f.pack(fill="x", pady=1)
            tk.Label(row_f, text=f"{label}:", width=14, anchor="w").pack(side="left")
            var = tk.StringVar(value="0")
            tk.Label(row_f, textvariable=var,
                     font=("Helvetica", 11, "bold"), anchor="w").pack(side="left")
            self.ctr_vars[label] = var

        # category breakdown
        cat_frame = tk.LabelFrame(mid, text="By Category", padx=8, pady=6)
        cat_frame.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.cat_text = tk.Text(cat_frame, height=5, width=28,
                                state="disabled", font=("Courier", 10))
        self.cat_text.pack(fill="both", expand=True)

        # warnings strip
        self.warn_var = tk.StringVar(value="")
        self.warn_label = tk.Label(root, textvariable=self.warn_var,
                                   fg="#b85c00", font=("Helvetica", 10),
                                   anchor="w", justify="left", wraplength=560)
        self.warn_label.grid(row=3, column=0, sticky="ew", padx=12, pady=(2, 0))

        # ── Bottom: decision history table ───────────────────────────── #
        tbl_frame = tk.LabelFrame(root, text="Decision History",
                                  padx=8, pady=6)
        tbl_frame.grid(row=4, column=0, sticky="nsew", padx=10, pady=(6, 10))
        root.rowconfigure(4, weight=3)

        cols = ("time", "code", "decision", "reason")
        self.tree = ttk.Treeview(tbl_frame, columns=cols,
                                 show="headings", height=12)
        for col, width, label in [
            ("time",     155, "Timestamp"),
            ("code",     110, "Code"),
            ("decision",  85, "Decision"),
            ("reason",   270, "Reason"),
        ]:
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor="w")

        self.tree.tag_configure("accepted", background="#d4edda")
        self.tree.tag_configure("rejected", background="#f8d7da")

        vsb = ttk.Scrollbar(tbl_frame, orient="vertical",
                            command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)

        # ── Status bar ───────────────────────────────────────────────── #
        self.status_var = tk.StringVar(value="Ready.")
        tk.Label(root, textvariable=self.status_var,
                 anchor="w", font=("Helvetica", 9),
                 fg="grey").grid(row=5, column=0, sticky="ew", padx=10)

    # ------------------------------------------------------------------ #
    #  Scan handler                                                        #
    # ------------------------------------------------------------------ #

    def _on_scan(self):
        from scanner import scan_ticket   # local import avoids circular dep

        code = self.code_var.get().strip().upper()
        self.code_var.set("")
        if not code:
            return

        result   = scan_ticket(code, self.df, self.rules_config)
        decision = result.get("decision", "?")
        reason   = result.get("reason", "")
        ts       = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # persist
        run = get_active_run()
        if run:
            append_to_run(run, result)
        else:
            append_to_session(result)

        self.session_log.append(result)

        # banner
        if decision == "ACCEPTED":
            self.banner_var.set(f"✅  ACCEPTED — {code}")
            self.banner.config(fg="#155724", bg="#d4edda")
        else:
            self.banner_var.set(f"❌  REJECTED — {reason}")
            self.banner.config(fg="#721c24", bg="#f8d7da")

        # table row
        tag = "accepted" if decision == "ACCEPTED" else "rejected"
        self.tree.insert("", 0, values=(ts, code, decision, reason), tags=(tag,))
        rows = self.tree.get_children()
        if len(rows) > HISTORY_ROWS:
            self.tree.delete(rows[-1])

        self._refresh_counters()

        run_label = f"run: {run}" if run else "default session"
        self.status_var.set(f"Last scan: {code} → {decision}  |  {run_label}")

    # ------------------------------------------------------------------ #
    #  Live counter refresh                                                #
    # ------------------------------------------------------------------ #

    def _refresh_counters(self):
        log = self.session_log
        total    = len(log)
        accepted = sum(1 for e in log if e.get("decision") == "ACCEPTED")
        rejected = total - accepted
        unique   = len({e.get("code") for e in log})

        self.ctr_vars["Total"].set(str(total))
        self.ctr_vars["Accepted"].set(str(accepted))
        self.ctr_vars["Rejected"].set(str(rejected))
        self.ctr_vars["Unique codes"].set(str(unique))

        # category breakdown
        cats = defaultdict(lambda: {"accepted": 0, "rejected": 0})
        for e in log:
            cat = e.get("category", "unknown")
            cats[cat]["accepted" if e.get("decision") == "ACCEPTED" else "rejected"] += 1

        lines = []
        for cat, c in sorted(cats.items()):
            lines.append(f"{cat:<12}  ✅{c['accepted']}  ❌{c['rejected']}")
        cat_text = "\n".join(lines) if lines else "No scans yet."

        self.cat_text.config(state="normal")
        self.cat_text.delete("1.0", "end")
        self.cat_text.insert("end", cat_text)
        self.cat_text.config(state="disabled")

        # suspicious warnings
        warnings = check_suspicious(log)
        self.warn_var.set("\n".join(warnings) if warnings else "")

        self.root.after(REFRESH_MS, self._refresh_counters)

    # ------------------------------------------------------------------ #
    #  Run                                                                 #
    # ------------------------------------------------------------------ #

    def run(self):
        self.root.mainloop()


def launch_ui(df, rules_config=None):
    TicketScannerUI(df, rules_config).run()