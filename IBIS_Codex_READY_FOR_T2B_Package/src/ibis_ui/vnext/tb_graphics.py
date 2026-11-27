from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox

from .model import directions, normalize_topology, topology_for, topology_label, role_pins


TOPOLOGY_OPTIONS = {
    "DRV": [("SE", "单端"), ("DIFF", "真差分"), ("PSEUDO_DIFF", "假差分")],
    "RCV": [("SE", "单端"), ("DIFF", "差分")],
}
CONNECTIONS = ("串联", "对地", "对电源", "差分跨接")


class GraphicalTBEditor(ttk.Frame):
    """Module-scoped visual template, role-pin mapping and loading editor."""

    def __init__(self, parent, panel):
        super().__init__(parent, padding=6)
        self.panel = panel
        self._pin_editor = None
        self._loading_items = {}
        self._selected_role = None

        header = ttk.Frame(self)
        header.pack(fill="x")
        self.module_label = ttk.Label(header, text="请先选择模块", font=("Microsoft YaHei UI", 9, "bold"))
        self.module_label.pack(side="left", fill="x", expand=True)

        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=(4, 3))
        self.drv_button = ttk.Button(controls, text="DRV", command=lambda: self.set_direction("DRV"))
        self.drv_button.pack(side="left", padx=(0, 4))
        self.rcv_button = ttk.Button(controls, text="RCV", command=lambda: self.set_direction("RCV"))
        self.rcv_button.pack(side="left", padx=(0, 8))
        ttk.Label(controls, text="拓扑：").pack(side="left")
        self.topology_var = tk.StringVar()
        self.topology_combo = ttk.Combobox(controls, textvariable=self.topology_var, state="readonly", width=9)
        self.topology_combo.pack(side="left")
        self.topology_combo.bind("<<ComboboxSelected>>", self.topology_changed)

        self.canvas = tk.Canvas(self, height=205, background="white", highlightthickness=1, highlightbackground="#c7d2e0")
        self.canvas.pack(fill="x", expand=False, pady=(2, 5))

        ttk.Label(self, text="引脚映射（角色 → 实际网表 Pin）").pack(anchor="w")
        self.pin_tree = ttk.Treeview(self, columns=("role", "actual"), show="headings", height=5)
        self.pin_tree.heading("role", text="引脚角色")
        self.pin_tree.heading("actual", text="实际 Pin 名称")
        self.pin_tree.column("role", width=112, minwidth=85, stretch=False)
        self.pin_tree.column("actual", width=150, minwidth=90, stretch=True)
        self.pin_tree.pack(fill="x", pady=(2, 3))
        self.pin_tree.bind("<Double-1>", self.edit_pin)
        self.pin_tree.bind("<<TreeviewSelect>>", self.pin_selected)

        load_header = ttk.Frame(self)
        load_header.pack(fill="x", pady=(3, 2))
        ttk.Label(load_header, text="Loading 列表").pack(side="left")
        ttk.Button(load_header, text="添加电阻", command=lambda: self.edit_loading("R")).pack(side="right", padx=(3, 0))
        ttk.Button(load_header, text="添加电容", command=lambda: self.edit_loading("C")).pack(side="right")

        self.loading_tree = ttk.Treeview(self, columns=("pin", "kind", "value", "connection"), show="headings", height=3)
        for key, label, width in (
            ("pin", "挂载引脚", 82),
            ("kind", "器件", 48),
            ("value", "参数", 65),
            ("connection", "连接方式", 75),
        ):
            self.loading_tree.heading(key, text=label)
            self.loading_tree.column(key, width=width, minwidth=45, stretch=True)
        self.loading_tree.pack(fill="x")
        self.loading_tree.bind("<Double-1>", lambda _event: self.edit_loading(None))
        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=(2, 0))
        ttk.Button(actions, text="编辑选中", command=lambda: self.edit_loading(None)).pack(side="right")
        ttk.Button(actions, text="删除选中", command=self.delete_loading).pack(side="right", padx=(0, 4))
        self.note = ttk.Label(
            self,
            text="图形化配置会保存到项目；当前兼容生成模式暂不将新增 Loading/角色映射写入旧模板。",
            foreground="#8a5a00",
            wraplength=320,
        )
        self.note.pack(anchor="w", pady=(4, 0))
        self.refresh()

    def _module(self):
        name = self.panel.selected_module
        return next((row for row in self.panel.data.get("modules", []) if row.get("name") == name), None)

    def _design(self):
        module = self.panel.selected_module
        direction = self.panel.selected_direction
        if not module or not direction:
            return {"pin_mapping": {}, "loading": []}
        key = module + "|" + direction
        designs = self.panel.data.setdefault("tb_designs", {})
        design = designs.setdefault(key, {"pin_mapping": {}, "loading": []})
        design.setdefault("pin_mapping", {})
        design.setdefault("loading", [])
        return design

    def refresh(self):
        module = self._module()
        if not module:
            self.module_label.configure(text="请先选择模块")
            self.topology_combo.configure(values=[])
            self.canvas.delete("all")
            self.pin_tree.delete(*self.pin_tree.get_children())
            self.loading_tree.delete(*self.loading_tree.get_children())
            return
        name = module.get("name", "")
        direction = self.panel.selected_direction or (directions(module) or ("DRV",))[0]
        if direction not in directions(module):
            direction = (directions(module) or ("DRV",))[0]
            self.panel.selected_direction = direction
        self.module_label.configure(text="模块：" + name)
        self.drv_button.configure(state="normal" if "DRV" in directions(module) else "disabled")
        self.rcv_button.configure(state="normal" if "RCV" in directions(module) else "disabled")
        self.drv_button.configure(style="Accent.TButton" if direction == "DRV" else "TButton")
        self.rcv_button.configure(style="Accent.TButton" if direction == "RCV" else "TButton")

        topology = topology_for(module, direction)
        options = TOPOLOGY_OPTIONS[direction]
        self.topology_combo.configure(values=[label for _code, label in options])
        self.topology_var.set(topology_label(topology, direction))
        self._draw(direction, topology)

        design = self._design()
        roles = role_pins(direction, topology)
        self.pin_tree.delete(*self.pin_tree.get_children())
        valid_roles = {role for role, _label in roles}
        for role, label in roles:
            actual = design["pin_mapping"].get(role, "")
            self.pin_tree.insert("", "end", iid=role, values=(label, actual))
        self._selected_role = next(iter(valid_roles), None)
        if self._selected_role and self.pin_tree.exists(self._selected_role):
            self.pin_tree.selection_set(self._selected_role)

        self.loading_tree.delete(*self.loading_tree.get_children())
        self._loading_items = {}
        labels = {role: label for role, label in roles}
        for index, item in enumerate(design["loading"]):
            iid = str(index)
            self._loading_items[iid] = item
            self.loading_tree.insert(
                "", "end", iid=iid,
                values=(labels.get(item.get("attach_to"), item.get("attach_to", "")),
                        "电阻" if item.get("component") == "R" else "电容",
                        item.get("value", ""),
                        item.get("connection", "对地")),
            )

    def set_direction(self, direction):
        if self.panel.selected_module:
            self.panel.select_module(self.panel.selected_module, direction)

    def topology_changed(self, _event=None):
        module = self._module()
        if not module:
            return
        direction = self.panel.selected_direction
        selected = self.topology_var.get()
        option_map = {label: code for code, label in TOPOLOGY_OPTIONS[direction]}
        code = option_map.get(selected)
        if not code:
            return
        module[direction.lower() + "_topology"] = code
        module["topology"] = module.get("drv_topology") or module.get("rcv_topology") or code
        self.panel.changed()
        self.refresh()

    def pin_selected(self, _event=None):
        selected = self.pin_tree.selection()
        self._selected_role = selected[0] if selected else None

    def edit_pin(self, event):
        row = self.pin_tree.identify_row(event.y)
        column = self.pin_tree.identify_column(event.x)
        if not row or column != "#2":
            return
        if self._pin_editor:
            self._pin_editor.destroy()
            self._pin_editor = None
        bbox = self.pin_tree.bbox(row, "actual")
        if not bbox:
            return
        design = self._design()
        value = str(design["pin_mapping"].get(row, ""))
        editor = ttk.Entry(self.pin_tree)
        editor.place(x=bbox[0], y=bbox[1], width=bbox[2], height=bbox[3])
        editor.insert(0, value)
        editor.focus_set()
        editor.selection_range(0, "end")
        self._pin_editor = editor

        def commit(_event=None):
            if self._pin_editor is not editor:
                return
            actual = editor.get().strip()
            design["pin_mapping"][row] = actual
            self._pin_editor = None
            editor.destroy()
            self.panel.changed()
            self.refresh()

        editor.bind("<Return>", commit)
        editor.bind("<FocusOut>", commit)
        editor.bind("<Escape>", lambda _event: (setattr(self, "_pin_editor", None), editor.destroy()))

    def edit_loading(self, component):
        module = self._module()
        if not module or not self.panel.selected_direction:
            messagebox.showinfo("Loading", "请先选择一个模块及 DRV/RCV 方向。", parent=self)
            return
        design = self._design()
        roles = role_pins(self.panel.selected_direction, topology_for(module, self.panel.selected_direction))
        if not roles:
            return
        selected = self.loading_tree.selection()
        editing = self._loading_items.get(selected[0]) if selected else None
        if component is None and editing is None:
            messagebox.showinfo("Loading", "请先选择一条 Loading 记录，或先选中一个 Pin 后添加器件。", parent=self)
            return
        initial_component = component or editing.get("component", "R")
        initial_role = editing.get("attach_to") if editing else (self._selected_role or roles[0][0])
        initial_value = editing.get("value", "50Ω" if initial_component == "R" else "1pF") if editing else ("50Ω" if initial_component == "R" else "1pF")
        initial_connection = editing.get("connection", "对地") if editing else "对地"

        window = tk.Toplevel(self)
        window.title("编辑 Loading" if editing else ("添加电阻" if initial_component == "R" else "添加电容"))
        window.transient(self.winfo_toplevel())
        window.resizable(False, False)
        body = ttk.Frame(window, padding=12)
        body.pack(fill="both", expand=True)
        role_labels = {role: label for role, label in roles}
        role_var = tk.StringVar(value=role_labels.get(initial_role, roles[0][1]))
        value_var = tk.StringVar(value=initial_value)
        connection_var = tk.StringVar(value=initial_connection)
        ttk.Label(body, text="挂载引脚").grid(row=0, column=0, sticky="w", pady=4)
        role_combo = ttk.Combobox(body, textvariable=role_var, values=[label for _role, label in roles], state="readonly", width=18)
        role_combo.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(body, text="器件类型").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Label(body, text="电阻" if initial_component == "R" else "电容").grid(row=1, column=1, sticky="w", pady=4)
        ttk.Label(body, text="参数").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(body, textvariable=value_var, width=21).grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Label(body, text="连接方式").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Combobox(body, textvariable=connection_var, values=CONNECTIONS, state="readonly", width=18).grid(row=3, column=1, sticky="ew", pady=4)
        body.columnconfigure(1, weight=1)

        def apply():
            value = value_var.get().strip()
            if not value:
                messagebox.showwarning("参数缺失", "请填写器件参数。", parent=window)
                return
            role_by_label = {label: role for role, label in roles}
            record = {
                "attach_to": role_by_label.get(role_var.get(), initial_role),
                "component": initial_component,
                "value": value,
                "connection": connection_var.get(),
            }
            if editing is not None:
                editing.update(record)
            else:
                design["loading"].append(record)
            window.destroy()
            self.panel.changed()
            self.refresh()

        actions = ttk.Frame(body)
        actions.grid(row=4, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(actions, text="取消", command=window.destroy).pack(side="right")
        ttk.Button(actions, text="确定", command=apply).pack(side="right", padx=(0, 6))
        window.grab_set()

    def delete_loading(self):
        selected = self.loading_tree.selection()
        if not selected:
            return
        design = self._design()
        index = int(selected[0])
        if 0 <= index < len(design["loading"]):
            del design["loading"][index]
            self.panel.changed()
            self.refresh()

    def _draw(self, direction, topology):
        canvas = self.canvas
        canvas.delete("all")
        purple, blue, text = "#7256c7", "#2d5f9d", "#172033"
        canvas.configure(height=205)
        if direction == "RCV":
            self._draw_rx(topology, blue, text)
        elif topology == "PSEUDO_DIFF":
            self._draw_pseudo(purple, text)
        elif topology == "DIFF":
            self._draw_true_diff(purple, text)
        else:
            self._draw_se(purple, text)

    def _pin(self, x1, y1, x2, y2, label, side, color, text_color):
        self.canvas.create_line(x1, y1, x2, y2, fill=color, width=2)
        self.canvas.create_oval(x2-5, y2-5, x2+5, y2+5, outline=color, fill="white", width=2)
        if side == "left":
            self.canvas.create_text(x2-8, y2, text=label, anchor="e", fill=text_color, font=("Microsoft YaHei UI", 9, "bold"))
        elif side == "right":
            self.canvas.create_text(x2+8, y2, text=label, anchor="w", fill=text_color, font=("Microsoft YaHei UI", 9, "bold"))
        elif side == "top":
            self.canvas.create_text(x2, y2-10, text=label, anchor="s", fill=text_color, font=("Microsoft YaHei UI", 9, "bold"))
        else:
            self.canvas.create_text(x2, y2+8, text=label, anchor="n", fill=text_color, font=("Microsoft YaHei UI", 9, "bold"))

    def _draw_se(self, color, text):
        c = self.canvas
        c.create_polygon(92, 28, 92, 178, 280, 103, fill="#fbfaff", outline=color, width=2)
        c.create_text(174, 103, text="TX\n（单端）", fill=text, font=("Microsoft YaHei UI", 11, "bold"), justify="center")
        self._pin(92, 78, 72, 78, "使能", "left", color, text)
        self._pin(92, 132, 72, 132, "输入", "left", color, text)
        self._pin(184, 28, 184, 8, "电源", "top", color, text)
        self._pin(184, 178, 184, 198, "地", "bottom", color, text)
        self._pin(280, 103, 328, 103, "输出", "right", color, text)

    def _draw_true_diff(self, color, text):
        c = self.canvas
        c.create_polygon(92, 28, 92, 178, 280, 103, fill="#fbfaff", outline=color, width=2)
        c.create_text(168, 103, text="TX\n（真差分）", fill=text, font=("Microsoft YaHei UI", 10, "bold"), justify="center")
        self._pin(10, 78, 72, 78, "使能", "left", color, text)
        self._pin(10, 132, 72, 132, "输入", "left", color, text)
        self._pin(184, 28, 184, 8, "电源", "top", color, text)
        self._pin(184, 178, 184, 198, "地", "bottom", color, text)
        self._pin(240, 82, 318, 82, "差分输出P", "right", color, text)
        self._pin(240, 132, 318, 132, "差分输出N", "right", color, text)

    def _draw_pseudo(self, color, text):
        c = self.canvas
        c.create_polygon(104, 20, 104, 190, 320, 105, fill="#fdfcff", outline=color, width=2)
        c.create_polygon(128, 48, 128, 105, 211, 76, fill="#ffffff", outline=color, width=2)
        c.create_polygon(128, 120, 128, 177, 211, 148, fill="#ffffff", outline=color, width=2)
        c.create_text(165, 76, text="TX\n(P)", fill=text, font=("Microsoft YaHei UI", 9, "bold"))
        c.create_text(165, 148, text="TX\n(N)", fill=text, font=("Microsoft YaHei UI", 9, "bold"))
        # One shared enable net fans out to both internal drivers.
        c.create_line(42, 63, 86, 63, 86, 76, 118, 76, fill=color, width=2)
        c.create_line(86, 63, 86, 148, 118, 148, fill=color, width=2)
        c.create_oval(82, 59, 90, 67, fill=color, outline=color)
        c.create_oval(37, 58, 47, 68, fill="white", outline=color, width=2)
        c.create_text(3, 63, text="使能", anchor="w", fill=text, font=("Microsoft YaHei UI", 9, "bold"))
        # A separate shared data net; it never joins the enable net.
        c.create_line(42, 178, 98, 178, 98, 94, 118, 94, fill=color, width=2)
        c.create_line(98, 178, 98, 166, 118, 166, fill=color, width=2)
        c.create_oval(94, 174, 102, 182, fill=color, outline=color)
        c.create_oval(37, 173, 47, 183, fill="white", outline=color, width=2)
        c.create_text(3, 178, text="输入", anchor="w", fill=text, font=("Microsoft YaHei UI", 9, "bold"))
        self._pin(212, 20, 212, 5, "电源", "top", color, text)
        self._pin(212, 190, 212, 203, "地", "bottom", color, text)
        self._pin(211, 76, 320, 76, "输出P", "right", color, text)
        self._pin(211, 148, 320, 148, "输出N", "right", color, text)

    def _draw_rx(self, topology, color, text):
        c = self.canvas
        c.create_rectangle(110, 56, 258, 152, fill="#f3f8ff", outline=color, width=2)
        c.create_text(184, 104, text="RX\n（差分）" if topology == "DIFF" else "RX\n（单端）",
                      fill=text, font=("Microsoft YaHei UI", 11, "bold"), justify="center")
        if topology == "DIFF":
            self._pin(110, 88, 92, 88, "差分输入P", "left", color, text)
            self._pin(110, 124, 92, 124, "差分输入N", "left", color, text)
        else:
            self._pin(110, 106, 92, 106, "输入", "left", color, text)
        self._pin(184, 56, 184, 35, "电源", "top", color, text)
        self._pin(184, 152, 184, 174, "地", "bottom", color, text)
