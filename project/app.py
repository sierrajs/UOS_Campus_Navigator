"""Tkinter GUI for looking up UOS course locations."""

from __future__ import annotations

import threading
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import messagebox, ttk

from course_catalog import CourseCatalog
from uos_api import CourseLocation, UosApiClient, UosApiError, load_api_key


def current_term() -> tuple[str, str]:
    today = date.today()
    return str(today.year), "10" if 3 <= today.month <= 8 else "20"


class CourseFinderApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("서울시립대 교과목 강의실 찾기")
        self.geometry("1080x620")
        self.minsize(900, 500)
        self.configure(bg="#f3f6fa")

        try:
            key = load_api_key(Path(__file__).with_name(".env"))
            self.client = UosApiClient(key)
            catalog_path = Path(__file__).with_name("data") / "courses_2026_20.json"
            self.catalog = CourseCatalog.load(catalog_path) if catalog_path.exists() else None
        except UosApiError as exc:
            messagebox.showerror("설정 오류", str(exc))
            self.destroy()
            return

        self._build_styles()
        self._build_ui()

    def _build_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Title.TLabel", font=("맑은 고딕", 22, "bold"), foreground="#12263a", background="#f3f6fa")
        style.configure("Sub.TLabel", font=("맑은 고딕", 10), foreground="#5b6b7c", background="#f3f6fa")
        style.configure("Card.TFrame", background="white")
        style.configure("Field.TLabel", font=("맑은 고딕", 10, "bold"), foreground="#27384a", background="white")
        style.configure("Search.TButton", font=("맑은 고딕", 10, "bold"), padding=(18, 10))
        style.configure("Treeview", font=("맑은 고딕", 10), rowheight=30, background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("맑은 고딕", 10, "bold"), background="#e7eef7", foreground="#24384e")

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, padding=28, style="Card.TFrame")
        outer.pack(fill="both", expand=True, padx=24, pady=24)

        header = ttk.Frame(outer, style="Card.TFrame")
        header.pack(fill="x")
        ttk.Label(header, text="교과목 강의실 찾기", style="Title.TLabel", background="white").pack(anchor="w")
        ttk.Label(
            header,
            text="WISE Open API를 이용해 분반별 건물 번호와 강의실을 조회합니다.",
            style="Sub.TLabel",
            background="white",
        ).pack(anchor="w", pady=(4, 20))

        form = ttk.Frame(outer, style="Card.TFrame")
        form.pack(fill="x", pady=(0, 18))
        year, term = current_term()
        self.year_var = tk.StringVar(value=year)
        self.term_var = tk.StringVar(value=term)
        self.subject_var = tk.StringVar(value="창의공학기초설계")

        ttk.Label(form, text="학년도", style="Field.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(form, text="학기", style="Field.TLabel").grid(row=0, column=1, sticky="w", padx=(12, 0))
        ttk.Label(form, text="교과목명", style="Field.TLabel").grid(row=0, column=2, sticky="w", padx=(12, 0))
        ttk.Entry(form, textvariable=self.year_var, width=9).grid(row=1, column=0, sticky="ew", pady=(5, 0))
        ttk.Combobox(
            form,
            textvariable=self.term_var,
            values=("10", "20"),
            state="readonly",
            width=8,
        ).grid(row=1, column=1, sticky="ew", padx=(12, 0), pady=(5, 0))
        self.subject_entry = ttk.Combobox(
            form,
            textvariable=self.subject_var,
            values=self.catalog.names if self.catalog else (),
        )
        self.subject_entry.grid(row=1, column=2, sticky="ew", padx=(12, 0), pady=(5, 0))
        self.search_button = ttk.Button(form, text="조회", style="Search.TButton", command=self.start_search)
        self.search_button.grid(row=1, column=3, padx=(12, 0), pady=(5, 0))
        form.columnconfigure(2, weight=1)
        self.subject_entry.bind("<Return>", lambda _event: self.start_search())
        self.subject_entry.bind("<KeyRelease>", self._update_suggestions)

        columns = ("section", "department", "professor", "building_no", "building", "room", "schedule", "space")
        self.tree = ttk.Treeview(outer, columns=columns, show="headings")
        headings = {
            "section": "분반",
            "department": "개설학과",
            "professor": "교수",
            "building_no": "건물 번호",
            "building": "건물명",
            "room": "강의실",
            "schedule": "수업시간",
            "space": "공간명",
        }
        widths = {"section": 55, "department": 120, "professor": 80, "building_no": 75, "building": 150, "room": 75, "schedule": 120, "space": 170}
        for column in columns:
            self.tree.heading(column, text=headings[column])
            self.tree.column(column, width=widths[column], minwidth=50, anchor="center")
        self.tree.column("department", anchor="w")
        self.tree.column("building", anchor="w")
        self.tree.column("space", anchor="w")

        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.status_var = tk.StringVar(value="교과목명을 입력하고 조회를 누르세요.")
        status = ttk.Label(self, textvariable=self.status_var, style="Sub.TLabel")
        status.place(relx=0.5, rely=1.0, y=-12, anchor="s")

    def start_search(self) -> None:
        year = self.year_var.get().strip()
        term = self.term_var.get().strip()
        subject = self.subject_var.get().strip()
        if not year.isdigit() or len(year) != 4:
            messagebox.showwarning("입력 확인", "학년도는 네 자리 숫자로 입력해 주세요.")
            return
        if not subject:
            messagebox.showwarning("입력 확인", "교과목명을 입력해 주세요.")
            return

        self.search_button.configure(state="disabled")
        self.status_var.set("학교 API에서 교과목과 강의실 정보를 조회하는 중입니다...")
        for item in self.tree.get_children():
            self.tree.delete(item)
        threading.Thread(
            target=self._search_worker,
            args=(year, term, subject),
            daemon=True,
        ).start()

    def _update_suggestions(self, _event: tk.Event) -> None:
        if not self.catalog:
            return
        query = self.subject_var.get().strip()
        self.subject_entry.configure(
            values=self.catalog.resolve(query, limit=30) if query else self.catalog.names
        )

    def _search_worker(self, year: str, term: str, subject: str) -> None:
        try:
            resolved = (
                self.catalog.resolve(subject)
                if self.catalog and self.catalog.applies_to(year, term)
                else []
            )
            if resolved:
                results = self.client.search_locations_for_names(year, term, resolved)
            else:
                results = self.client.search_locations(year, term, subject)
            self.after(0, lambda: self._show_results(results, subject, resolved))
        except Exception as exc:
            safe_message = str(exc) if isinstance(exc, UosApiError) else "조회 중 예상치 못한 오류가 발생했습니다."
            self.after(0, lambda: self._show_error(safe_message))

    def _show_results(
        self, results: list[CourseLocation], subject: str, resolved: list[str] | None = None
    ) -> None:
        for row in results:
            self.tree.insert(
                "",
                "end",
                values=(
                    row.section,
                    row.department,
                    row.professor,
                    row.building_number,
                    row.building_name,
                    row.room,
                    row.schedule,
                    row.space_name or "-",
                ),
            )
        if results:
            resolution = ""
            if resolved and len(resolved) == 1 and resolved[0] != subject:
                resolution = f" → '{resolved[0]}'"
            self.status_var.set(f"'{subject}'{resolution} 강의 위치 {len(results)}건을 찾았습니다.")
        else:
            self.status_var.set(f"'{subject}'의 강의 위치를 찾지 못했습니다.")
        self.search_button.configure(state="normal")

    def _show_error(self, message: str) -> None:
        self.status_var.set("조회에 실패했습니다.")
        self.search_button.configure(state="normal")
        messagebox.showerror("조회 오류", message)


if __name__ == "__main__":
    CourseFinderApp().mainloop()
