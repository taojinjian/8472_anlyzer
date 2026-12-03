# -*- coding: utf-8 -*-
"""SFF-8472 写码文件分析器 — tkinter GUI。

布局:
  菜单栏 / 工具栏(打开+保存) / 校验和徽章行 / 摘要行
  Notebook: 字段解码(Treeview) | 文本报告 | HEX 数据
  状态栏

解析在 UI 线程同步执行(文件 ≤512 字节, 毫秒级)。
"""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, ttk

from sff8472 import __version__, build_report, parse_file, to_json, write_json, write_text
from sff8472.hexdump import hexdump
from sff8472.model import ParseResult

APP_TITLE = f"SFF-8472 写码文件分析器 v{__version__}"

# 徽章配色: 绿=通过 红=失败 灰=不适用
_BADGE_COLORS = {
    "ok":   ("#e6f4ea", "#137333"),   # (背景, 前景)
    "fail": ("#fdecea", "#c5221f"),
    "na":   ("#f1f3f4", "#5f6368"),
}

FILETYPES = [
    ("写码文件 (*.bin)", "*.bin"),
    ("二进制文件 (*.bin *.dat *.eep *.hex *.rom)", "*.bin *.dat *.eep *.hex *.rom"),
    ("所有文件", "*.*"),
]


class AnalyzerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title(APP_TITLE)
        root.geometry("1180x720")
        root.minsize(900, 520)

        self._result: ParseResult | None = None

        self._init_menu()
        self._init_toolbar()
        self._init_badges()
        self._init_summary()
        self._init_notebook()
        self._init_statusbar()

        # 初始状态: 未加载文件
        self._set_loaded(False)

        # 命令行传入文件则直接打开
        if len(sys.argv) > 1 and Path(sys.argv[1]).is_file():
            self.open_path(sys.argv[1])

    # ------------------------------------------------------------------ 菜单
    def _init_menu(self) -> None:
        menubar = tk.Menu(self.root)
        m_file = tk.Menu(menubar, tearoff=0)
        m_file.add_command(label="打开文件…\tCtrl+O", command=self.on_open)
        m_file.add_separator()
        m_file.add_command(label="保存文本报告…\tCtrl+S", command=self.on_save_txt)
        m_file.add_command(label="保存 JSON…", command=self.on_save_json)
        m_file.add_separator()
        m_file.add_command(label="退出", command=self.root.destroy)
        menubar.add_cascade(label="文件", menu=m_file)

        m_help = tk.Menu(menubar, tearoff=0)
        m_help.add_command(label="关于", command=self.on_about)
        menubar.add_cascade(label="帮助", menu=m_help)

        self.root.config(menu=menubar)
        self.root.bind("<Control-o>", lambda e: self.on_open())
        self.root.bind("<Control-s>", lambda e: self.on_save_txt())

    # ---------------------------------------------------------------- 工具栏
    def _init_toolbar(self) -> None:
        bar = ttk.Frame(self.root, padding=(8, 6))
        bar.pack(fill="x")
        ttk.Button(bar, text="打开文件…", command=self.on_open).pack(side="left")
        self.lbl_file = ttk.Label(bar, text="尚未加载文件", foreground="#5f6368")
        self.lbl_file.pack(side="left", padx=10)
        self.btn_txt = ttk.Button(bar, text="保存 TXT", command=self.on_save_txt)
        self.btn_json = ttk.Button(bar, text="保存 JSON", command=self.on_save_json)
        self.btn_txt.pack(side="right")
        self.btn_json.pack(side="right", padx=(0, 6))

    # ---------------------------------------------------------------- 徽章行
    def _init_badges(self) -> None:
        bar = ttk.Frame(self.root, padding=(8, 0))
        bar.pack(fill="x")
        self.badges: dict[str, tk.Label] = {}
        for name in ("CC_BASE", "CC_EXT", "CC_DMI"):
            lbl = tk.Label(bar, text=f"{name} —", padx=10, pady=3,
                           font=("Microsoft YaHei UI", 10, "bold"))
            lbl.pack(side="left", padx=(0, 8))
            self.badges[name] = lbl

    def _badge(self, name: str, state: str, text: str) -> None:
        bg, fg = _BADGE_COLORS[state]
        self.badges[name].config(text=text, bg=bg, fg=fg)

    def _set_badges(self, result: ParseResult) -> None:
        by_name = {c.name: c for c in result.checksums}
        for name in ("CC_BASE", "CC_EXT", "CC_DMI"):
            c = by_name.get(name)
            if c is None:
                self._badge(name, "na", f"{name} —")
            elif c.valid:
                self._badge(name, "ok", f"{name} 通过 {c.stored:02X}h ✓")
            else:
                self._badge(name, "fail",
                            f"{name} 失败 存{c.stored:02X}≠算{c.computed:02X} ✗")

    # ---------------------------------------------------------------- 摘要行
    def _init_summary(self) -> None:
        self.lbl_summary = ttk.Label(self.root, text="", padding=(8, 6),
                                     foreground="#202124",
                                     font=("Microsoft YaHei UI", 10))
        self.lbl_summary.pack(fill="x", anchor="w")

    def _set_summary(self, result: ParseResult) -> None:
        s = result.summary
        kind = s.identifier + (f" · {s.cable_type}" if s.cable_type else "")
        rate = f"{s.nominal_rate_gbd:g} GBd" if s.nominal_rate_gbd is not None else "未指定"
        wl = f"{s.wavelength_nm} nm" if s.wavelength_nm else "—"
        parts = [
            f"类型: {kind}",
            f"厂商: {s.vendor or '—'}",
            f"料号: {s.part_number or '—'}",
            f"SN: {s.serial or '—'}",
            f"日期: {s.date_code or '—'}",
            f"速率: {rate}",
            f"长度: {s.length_desc or '未标明'}",
            f"波长: {wl}",
            f"校准: {s.calibration or '—'}",
            f"规范: {s.rev_compliance or '—'}",
        ]
        self.lbl_summary.config(text="  |  ".join(parts))

    # --------------------------------------------------------------- Notebook
    def _init_notebook(self) -> None:
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=8, pady=(4, 0))

        # Tab 1: 字段解码 Treeview
        tab1 = ttk.Frame(self.nb)
        self.nb.add(tab1, text=" 字段解码 ")
        cols = ("addr", "size", "raw", "field", "value")
        self.tree = ttk.Treeview(tab1, columns=cols, show="tree headings",
                                 selectmode="browse")
        self.tree.heading("#0", text="页 / 分组")
        self.tree.column("#0", width=230, stretch=False)
        widths = {"addr": 90, "size": 50, "raw": 170, "field": 300, "value": 460}
        for col in cols:
            self.tree.heading(col, text={
                "addr": "地址", "size": "长", "raw": "原始值",
                "field": "字段", "value": "解码值"}[col])
            self.tree.column(col, width=widths[col],
                             stretch=(col == "value"), anchor="w")
        vsb = ttk.Scrollbar(tab1, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.tag_configure("warn", foreground="#b06000")
        self.tree.tag_configure("bad", foreground="#c5221f")
        self.tree.tag_configure("group", font=("Microsoft YaHei UI", 10, "bold"))
        self.tree.bind("<Double-1>", self._on_tree_double)

        # Tab 2: 文本报告
        tab2 = ttk.Frame(self.nb)
        self.nb.add(tab2, text=" 文本报告 ")
        self.txt_report = tk.Text(tab2, wrap="none", state="disabled",
                                  font=("Microsoft YaHei UI", 10),
                                  background="#ffffff", relief="flat")
        vsb2 = ttk.Scrollbar(tab2, orient="vertical", command=self.txt_report.yview)
        self.txt_report.configure(yscrollcommand=vsb2.set)
        self.txt_report.pack(side="left", fill="both", expand=True)
        vsb2.pack(side="right", fill="y")

        # Tab 3: HEX 数据
        tab3 = ttk.Frame(self.nb)
        self.nb.add(tab3, text=" HEX 数据 ")
        self.txt_hex = tk.Text(tab3, wrap="none", state="disabled",
                               font=("Consolas", 10),
                               background="#ffffff", relief="flat")
        vsb3 = ttk.Scrollbar(tab3, orient="vertical", command=self.txt_hex.yview)
        self.txt_hex.configure(yscrollcommand=vsb3.set)
        self.txt_hex.pack(side="left", fill="both", expand=True)
        vsb3.pack(side="right", fill="y")

    @staticmethod
    def _truncate_hex(hexstr: str, max_bytes: int = 8) -> str:
        parts = hexstr.split(" ")
        if len(parts) <= max_bytes:
            return hexstr
        return " ".join(parts[:max_bytes]) + " …"

    def _fill_tree(self, result: ParseResult) -> None:
        self.tree.delete(*self.tree.get_children())
        for page in ("A0h", "A2h"):
            fields = result.fields_of_page(page)
            if not fields:
                continue
            current_section = None
            group_iid: str = ""
            for f in fields:
                if f.section != current_section:
                    current_section = f.section
                    group_iid = self.tree.insert(
                        "", "end", text=f"{page} · {f.section}",
                        open=True, tags=("group",))
                tags: tuple[str, ...] = ()
                if f.note:
                    tags = ("warn",)
                self.tree.insert(group_iid, "end",
                                 text=f"{page} {f.addr}",
                                 values=(f"0x{f.addr:02X}"
                                         + (f"-{f.addr + f.size - 1:02X}"
                                            if f.size > 1 else ""),
                                         f.size,
                                         self._truncate_hex(f.hex),
                                         f.name, f.value),
                                 tags=tags)

    def _on_tree_double(self, _event) -> None:
        """双击行 → 复制解码内容到剪贴板。"""
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        parent = self.tree.parent(sel[0])
        if not values:
            return
        text = " | ".join(str(v) for v in values)
        # note 信息不在列中, 从结果里找回
        if parent and self._result:
            page_prefix = self.tree.item(parent, "text").split(" ")[0]
            for f in self._result.fields_of_page(page_prefix):
                if f"0x{f.addr:02X}" == str(values[0]).split("-")[0]:
                    if f.note:
                        text += f"  ! {f.note}"
                    break
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self._set_status("已复制到剪贴板")

    def _set_text(self, widget: tk.Text, content: str) -> None:
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.config(state="disabled")

    def _fill_report_tab(self, result: ParseResult) -> None:
        self._set_text(self.txt_report, build_report(result))

    def _fill_hex_tab(self, result: ParseResult) -> None:
        parts: list[str] = []
        if result.a0 is not None:
            parts.append("── A0h 页 ──")
            parts.append(hexdump(result.a0[:128], base=0))
            if len(result.a0) > 128:
                parts.append("")
                parts.append("── A0h 字节 128-255 (保留区) ──")
                parts.append(hexdump(result.a0[128:], base=128))
        if result.a2 is not None:
            parts.append("")
            parts.append("── A2h 诊断页 ──")
            parts.append(hexdump(result.a2, base=0))
        self._set_text(self.txt_hex, "\n".join(parts))

    # ---------------------------------------------------------------- 状态栏
    def _init_statusbar(self) -> None:
        self.lbl_status = ttk.Label(self.root, text="就绪 — 请打开一个写码文件",
                                    padding=(8, 4), foreground="#5f6368",
                                    anchor="w")
        self.lbl_status.pack(fill="x", side="bottom")

    def _set_status(self, text: str) -> None:
        self.lbl_status.config(text=text)

    # ------------------------------------------------------------------- 动作
    def _set_loaded(self, loaded: bool) -> None:
        state = "normal" if loaded else "disabled"
        self.btn_txt.config(state=state)
        self.btn_json.config(state=state)
        if not loaded:
            for name in ("CC_BASE", "CC_EXT", "CC_DMI"):
                self._badge(name, "na", f"{name} —")
            self.lbl_summary.config(text="")

    def on_open(self) -> None:
        path = filedialog.askopenfilename(
            title="打开写码文件", filetypes=FILETYPES)
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> None:
        try:
            result = parse_file(path)
        except ValueError as exc:
            messagebox.showerror("无法分析", f"{path}\n\n{exc}")
            return
        except OSError as exc:
            messagebox.showerror("无法读取文件", f"{path}\n\n{exc}")
            return
        self._result = result
        self._set_loaded(True)
        self._set_badges(result)
        self._set_summary(result)
        self._fill_tree(result)
        self._fill_report_tab(result)
        self._fill_hex_tab(result)
        self.nb.select(0)
        self.lbl_file.config(
            text=f"{result.source} · {result.size} 字节 · {result.layout_desc}",
            foreground="#202124")
        status = f"{result.path or result.source}"
        if result.warnings:
            status = f"警告 {len(result.warnings)} 条 | {status}"
        self._set_status(status)

    def _default_save_name(self, suffix: str) -> Path:
        base = Path(self._result.source).stem if self._result else "report"
        return Path(f"{base}{suffix}")

    def on_save_txt(self) -> None:
        if not self._result:
            return
        path = filedialog.asksaveasfilename(
            title="保存文本报告",
            defaultextension=".txt",
            initialfile=str(self._default_save_name(".报告.txt")),
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            write_text(self._result, path)
        except OSError as exc:
            messagebox.showerror("保存失败", str(exc))
            return
        self._set_status(f"文本报告已保存: {path}")

    def on_save_json(self) -> None:
        if not self._result:
            return
        path = filedialog.asksaveasfilename(
            title="保存 JSON",
            defaultextension=".json",
            initialfile=str(self._default_save_name(".json")),
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            write_json(self._result, path)
        except OSError as exc:
            messagebox.showerror("保存失败", str(exc))
            return
        self._set_status(f"JSON 已保存: {path}")

    def on_about(self) -> None:
        messagebox.showinfo(
            "关于",
            f"{APP_TITLE}\n\n"
            "分析符合 SFF-8472 标准的光模块写码文件 (EEPROM 镜像)。\n"
            "支持 128 / 256 / 512 字节布局, 自动识别。\n\n"
            "解码依据:\n"
            "  · SFF-8472 Rev 12.5a (Management Interface for SFP+)\n"
            "  · SFF-8024 Rev 4.13 (Module Management Reference Code Tables)\n\n"
            "对不规范编码按规范如实解读, 并在提示中给出备选说明;\n"
            "本工具不修改任何文件内容, 报告中的对齐以等宽字体为佳。")


def main() -> None:
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    AnalyzerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
