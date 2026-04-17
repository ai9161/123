from __future__ import annotations

import json
import tkinter as tk
from tkinter import filedialog, messagebox

from engine import ExamSchedulerEngine

class ExamSchedulerUI(tk.Frame):
    """
    兼容 app.py 的调用方式：
        ExamSchedulerUI(root, engine, storage)

    核心功能：
    1) 点击老师/教师单元格 -> 高亮该老师所有场次
    2) 拖拽时仅高亮“可交换/可移动”的目标
       - 可交换的老师：高亮其所有场次
       - 空位且可移动：高亮目标空位
       - 不可交换：不改变颜色
    3) Esc 取消拖拽
    """

    # 颜色
    COLOR_BG = "#f5f6fa"
    COLOR_PANEL = "#ffffff"
    COLOR_TEXT = "#222222"
    COLOR_MUTED = "#666666"

    COLOR_EMPTY = "#f2f3f5"
    COLOR_OCCUPIED = "#ffffff"
    COLOR_SELECTED = "#fff3b0"      # 点击老师后的高亮
    COLOR_HOVER = "#cfe9ff"         # 拖拽预览高亮
    COLOR_DRAG_SOURCE = "#ffd6d6"   # 拖拽源
    COLOR_CONFLICT = "#ffc7c7"      # 冲突

    THRESHOLD_DRAG = 4  # 鼠标移动超过该值才算真正拖拽

    def __init__(self, root, engine: ExamSchedulerEngine, storage=None):
        super().__init__(root, bg=self.COLOR_BG)
        self.root = root
        self.engine = engine
        self.storage = storage

        self.root.title("考试监考排班系统")
        self.root.geometry("1450x900")
        self.root.minsize(1200, 760)

        # 状态
        self.selected_teacher_id: str | None = None

        self.drag_pending = False
        self.dragging = False
        self.drag_source_cell = None
        self.drag_source_teacher_id = None
        self.drag_hover_cell = None
        self.drag_hover_teacher_id = None
        self.drag_hover_valid = False
        self.drag_start_x = 0
        self.drag_start_y = 0

        self.widget_to_cell: dict[tk.Widget, tuple] = {}
        self.cell_frames: dict[tuple, tk.Widget] = {}
        self.cell_labels: dict[tuple, tk.Widget] = {}
        self.cell_infos: dict[tuple, dict] = {}
        self.conflict_keys: set[tuple] = set()

        self.teacher_index_map: dict[str, int] = {}

        self._build_ui()

        # 全局绑定
        self.bind_all("<B1-Motion>", self._on_global_motion, add="+")
        self.bind_all("<ButtonRelease-1>", self._on_global_release, add="+")
        self.bind_all("<Escape>", lambda e: self.cancel_drag_operation(), add="+")

        self.pack(fill="both", expand=True)
        self.refresh_all()

    # =====================================================
    # UI 构建
    # =====================================================

    def _build_ui(self):
        # 顶部工具栏
        toolbar = tk.Frame(self, bg=self.COLOR_PANEL, bd=1, relief="solid")
        toolbar.pack(side="top", fill="x", padx=8, pady=8)

        btn_style = dict(
            bg="#f8f9fb",
            fg=self.COLOR_TEXT,
            activebackground="#e8eef7",
            activeforeground=self.COLOR_TEXT,
            relief="raised",
            bd=1,
            padx=12,
            pady=6,
            cursor="hand2",
        )

        tk.Button(toolbar, text="刷新", command=self.refresh_all, **btn_style).pack(side="left", padx=5, pady=6)
        tk.Button(toolbar, text="生成排班", command=self.generate_arrangement, **btn_style).pack(side="left", padx=5, pady=6)
        tk.Button(toolbar, text="检查冲突", command=self.show_conflicts, **btn_style).pack(side="left", padx=5, pady=6)
        tk.Button(toolbar, text="清除高亮", command=self.clear_selection, **btn_style).pack(side="left", padx=5, pady=6)
        tk.Button(toolbar, text="保存 JSON", command=self.save_json, **btn_style).pack(side="left", padx=5, pady=6)
        tk.Button(toolbar, text="打开 JSON", command=self.load_json, **btn_style).pack(side="left", padx=5, pady=6)

        # 主区域
        main = tk.Frame(self, bg=self.COLOR_BG)
        main.pack(side="top", fill="both", expand=True, padx=8, pady=(0, 8))

        # 左侧教师列表
        left = tk.Frame(main, bg=self.COLOR_PANEL, bd=1, relief="solid", width=270)
        left.pack(side="left", fill="y", padx=(0, 8))
        left.pack_propagate(False)

        tk.Label(
            left,
            text="教师列表（点击高亮）",
            bg=self.COLOR_PANEL,
            fg=self.COLOR_TEXT,
            font=("Microsoft YaHei", 11, "bold"),
            anchor="w",
            padx=10,
            pady=8,
        ).pack(fill="x")

        self.teacher_listbox = tk.Listbox(
            left,
            activestyle="none",
            selectmode="browse",
            bg="#ffffff",
            fg=self.COLOR_TEXT,
            highlightthickness=0,
            bd=1,
            relief="solid",
            font=("Microsoft YaHei", 10),
        )
        self.teacher_listbox.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=(0, 10))

        teacher_scroll = tk.Scrollbar(left, orient="vertical", command=self.teacher_listbox.yview)
        teacher_scroll.pack(side="right", fill="y", padx=(0, 10), pady=(0, 10))
        self.teacher_listbox.configure(yscrollcommand=teacher_scroll.set)
        self.teacher_listbox.bind("<<ListboxSelect>>", self._on_teacher_list_select)

        # 右侧排班区
        right = tk.Frame(main, bg=self.COLOR_PANEL, bd=1, relief="solid")
        right.pack(side="left", fill="both", expand=True)

        top_info = tk.Frame(right, bg=self.COLOR_PANEL)
        top_info.pack(side="top", fill="x")

        self.title_label = tk.Label(
            top_info,
            text="排班表",
            bg=self.COLOR_PANEL,
            fg=self.COLOR_TEXT,
            font=("Microsoft YaHei", 12, "bold"),
            anchor="w",
            padx=10,
            pady=8,
        )
        self.title_label.pack(side="left", fill="x", expand=True)

        self.status_label = tk.Label(
            top_info,
            text="提示：点击教师可高亮所有场次；拖拽时鼠标经过即预览，松开即交换",
            bg=self.COLOR_PANEL,
            fg=self.COLOR_MUTED,
            font=("Microsoft YaHei", 10),
            anchor="e",
            padx=10,
            pady=8,
        )
        self.status_label.pack(side="right")

        canvas_wrap = tk.Frame(right, bg=self.COLOR_PANEL)
        canvas_wrap.pack(side="top", fill="both", expand=True)

        self.canvas = tk.Canvas(canvas_wrap, bg=self.COLOR_PANEL, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)

        v_scroll = tk.Scrollbar(canvas_wrap, orient="vertical", command=self.canvas.yview)
        v_scroll.pack(side="right", fill="y")

        h_scroll = tk.Scrollbar(right, orient="horizontal", command=self.canvas.xview)
        h_scroll.pack(side="bottom", fill="x")

        self.canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        self.schedule_frame = tk.Frame(self.canvas, bg=self.COLOR_PANEL)
        self.schedule_window = self.canvas.create_window((0, 0), window=self.schedule_frame, anchor="nw")

        self.schedule_frame.bind("<Configure>", self._on_schedule_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

    # =====================================================
    # 刷新
    # =====================================================

    def refresh_all(self):
        self.engine.refresh()
        self._refresh_teacher_list()
        self._rebuild_schedule_grid()
        self.refresh_colors_only()
        self._sync_teacher_list_selection()
        self._update_status_summary()

    def _update_status_summary(self):
        teachers = len(getattr(self.engine.bundle, "teachers", []))
        rooms = len(getattr(self.engine.bundle, "rooms", []))
        subjects = len(getattr(self.engine.bundle, "subjects", []))
        conflicts = len(self.engine.get_conflicts())

        if self.selected_teacher_id:
            name = self.engine.get_teacher_name(self.selected_teacher_id)
            workload = self.engine.compute_workload().get(self.selected_teacher_id, 0)
            self.status_label.config(
                text=f"已选中：{name} | 工作量：{workload} | 冲突：{conflicts} | 教师/考室/科目：{teachers}/{rooms}/{subjects}"
            )
        else:
            self.status_label.config(
                text=f"提示：点击教师可高亮所有场次；拖拽时鼠标经过即预览，松开即交换 | 冲突：{conflicts} | 教师/考室/科目：{teachers}/{rooms}/{subjects}"
            )

    def _refresh_teacher_list(self):
        self.teacher_listbox.delete(0, tk.END)
        self.teacher_index_map.clear()

        workload = self.engine.compute_workload()
        teachers = getattr(self.engine.bundle, "teachers", [])

        for idx, teacher in enumerate(teachers):
            self.teacher_index_map[teacher.id] = idx
            count = workload.get(teacher.id, 0)
            limit = self.engine.get_teacher_limit(teacher) if hasattr(self.engine, "get_teacher_limit") else getattr(teacher, "limit", 999999)
            name = getattr(teacher, "name", str(teacher.id))
            line = f"{name}  ({count}/{limit if limit < 999999 else '∞'})"
            self.teacher_listbox.insert(tk.END, line)

    def _sync_teacher_list_selection(self):
        if not self.selected_teacher_id:
            self.teacher_listbox.selection_clear(0, tk.END)
            return

        idx = self.teacher_index_map.get(self.selected_teacher_id)
        if idx is None:
            self.teacher_listbox.selection_clear(0, tk.END)
            return

        self.teacher_listbox.selection_clear(0, tk.END)
        self.teacher_listbox.selection_set(idx)
        self.teacher_listbox.see(idx)

    def _rebuild_schedule_grid(self):
        for child in self.schedule_frame.winfo_children():
            child.destroy()

        self.widget_to_cell.clear()
        self.cell_frames.clear()
        self.cell_labels.clear()
        self.cell_infos.clear()
        self.conflict_keys.clear()

        # 冲突先算好
        for c in self.engine.get_conflicts():
            self.conflict_keys.add((c["room_id"], c["subject_code"], c["slot_idx"]))

        exam_matrix = getattr(self.engine.bundle, "exam_matrix", [])
        if not exam_matrix:
            tk.Label(
                self.schedule_frame,
                text="暂无排班数据",
                bg=self.COLOR_PANEL,
                fg=self.COLOR_MUTED,
                font=("Microsoft YaHei", 11),
                padx=20,
                pady=20,
            ).pack(anchor="w")
            return

        # 计算最大 slot 数，统一列数
        max_slots = 0
        for item in exam_matrix:
            for _, arr in item.get("slots", {}).items():
                max_slots = max(max_slots, len(arr))

        # 表头
        header = tk.Frame(self.schedule_frame, bg=self.COLOR_PANEL)
        header.grid(row=0, column=0, sticky="nsew", padx=6, pady=(6, 0))

        tk.Label(
            header,
            text="考室 / 科目",
            bg="#eef2f7",
            fg=self.COLOR_TEXT,
            font=("Microsoft YaHei", 10, "bold"),
            relief="solid",
            bd=1,
            padx=10,
            pady=8,
            width=18,
        ).grid(row=0, column=0, sticky="nsew", padx=2, pady=2)

        for i in range(max_slots):
            tk.Label(
                header,
                text=f"监考{i+1}",
                bg="#eef2f7",
                fg=self.COLOR_TEXT,
                font=("Microsoft YaHei", 10, "bold"),
                relief="solid",
                bd=1,
                padx=10,
                pady=8,
                width=14,
            ).grid(row=0, column=i + 1, sticky="nsew", padx=2, pady=2)

        row_index = 1
        for item in exam_matrix:
            room = self.engine.get_room(item.get("room_id"))
            room_name = room.name if room else str(item.get("room_id"))

            # 考室标题
            room_header = tk.Frame(self.schedule_frame, bg=self.COLOR_PANEL)
            room_header.grid(row=row_index, column=0, columnspan=max_slots + 1, sticky="ew", padx=6, pady=(10, 0))

            tk.Label(
                room_header,
                text=room_name,
                bg="#dbeafe",
                fg=self.COLOR_TEXT,
                font=("Microsoft YaHei", 11, "bold"),
                anchor="w",
                padx=10,
                pady=6,
                relief="solid",
                bd=1,
            ).pack(fill="x")

            row_index += 1

            for subject_code, arr in item.get("slots", {}).items():
                subject = self.engine.get_subject(subject_code)
                subject_name = subject.name if subject else subject_code

                row = tk.Frame(self.schedule_frame, bg=self.COLOR_PANEL)
                row.grid(row=row_index, column=0, sticky="nsew", padx=6, pady=2)

                # 科目名
                subject_label = tk.Label(
                    row,
                    text=subject_name,
                    bg="#f7f7fb",
                    fg=self.COLOR_TEXT,
                    font=("Microsoft YaHei", 10, "bold"),
                    relief="solid",
                    bd=1,
                    padx=10,
                    pady=8,
                    width=18,
                    anchor="center",
                )
                subject_label.grid(row=0, column=0, sticky="nsew", padx=2, pady=2)

                # 监考位
                for slot_idx in range(max_slots):
                    teacher_id = arr[slot_idx] if slot_idx < len(arr) else ""
                    teacher_name = self.engine.get_teacher_name(teacher_id) if teacher_id else ""

                    cell_key = (item["room_id"], subject_code, slot_idx)
                    cell_info = {
                        "room_id": item["room_id"],
                        "room_name": room_name,
                        "subject_code": subject_code,
                        "subject_name": subject_name,
                        "slot_idx": slot_idx,
                        "teacher_id": teacher_id,
                        "teacher_name": teacher_name,
                    }

                    cell_frame = tk.Frame(
                        row,
                        bg=self.COLOR_PANEL,
                        relief="solid",
                        bd=1,
                        width=140,
                        height=42,
                    )
                    cell_frame.grid(row=0, column=slot_idx + 1, sticky="nsew", padx=2, pady=2)
                    cell_frame.grid_propagate(False)

                    cell_label = tk.Label(
                        cell_frame,
                        text=teacher_name if teacher_name else "空",
                        bg=self._base_cell_bg(cell_key, cell_info),
                        fg=self.COLOR_TEXT if teacher_name else self.COLOR_MUTED,
                        font=("Microsoft YaHei", 10),
                        wraplength=120,
                        justify="center",
                        padx=4,
                        pady=4,
                    )
                    cell_label.pack(fill="both", expand=True)

                    self.widget_to_cell[cell_frame] = cell_key
                    self.widget_to_cell[cell_label] = cell_key
                    self.cell_frames[cell_key] = cell_frame
                    self.cell_labels[cell_key] = cell_label
                    self.cell_infos[cell_key] = cell_info

                    # 绑定事件
                    for w in (cell_frame, cell_label):
                        w.bind("<Button-1>", lambda e, ck=cell_key: self._on_cell_left_click(e, ck), add="+")
                        w.bind("<Button-3>", lambda e, ck=cell_key: self._on_cell_right_click(e, ck), add="+")
                        w.bind("<Enter>", lambda e, ck=cell_key: self._on_cell_enter(e, ck), add="+")
                        w.bind("<Leave>", lambda e, ck=cell_key: self._on_cell_leave(e, ck), add="+")

                row_index += 1

        self.schedule_frame.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_schedule_frame_configure(self, event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self.canvas.itemconfigure(self.schedule_window, width=event.width)

    # =====================================================
    # 颜色逻辑
    # =====================================================

    def _base_cell_bg(self, cell_key, cell_info):
        teacher_id = cell_info.get("teacher_id") or ""

        if not teacher_id:
            bg = self.COLOR_EMPTY
        else:
            bg = self.COLOR_OCCUPIED

        # 冲突优先
        if cell_key in self.conflict_keys:
            bg = self.COLOR_CONFLICT

        return bg

    def refresh_colors_only(self):
        """
        只刷新颜色，不重建界面。
        """
        # 重新计算冲突集合（避免交换/清空后残留）
        self.conflict_keys.clear()
        for c in self.engine.get_conflicts():
            self.conflict_keys.add((c["room_id"], c["subject_code"], c["slot_idx"]))

        for cell_key, label in self.cell_labels.items():
            info = self.cell_infos[cell_key]
            bg = self._base_cell_bg(cell_key, info)
            fg = self.COLOR_TEXT if info.get("teacher_id") else self.COLOR_MUTED

            # 点击老师后的高亮
            if self.selected_teacher_id and info.get("teacher_id") == self.selected_teacher_id:
                bg = self.COLOR_SELECTED

            # 拖拽源
            if self.dragging and cell_key == self.drag_source_cell:
                bg = self.COLOR_DRAG_SOURCE

            # 拖拽预览：
            # 1) 如果目标为空：只高亮该空位
            # 2) 如果目标有老师：只在“可交换”时高亮该老师所有场次
            if self.dragging and self.drag_hover_valid:
                if self.drag_hover_teacher_id is None:
                    if cell_key == self.drag_hover_cell:
                        bg = self.COLOR_HOVER
                else:
                    if info.get("teacher_id") == self.drag_hover_teacher_id:
                        bg = self.COLOR_HOVER

            label.configure(bg=bg, fg=fg)

            frame = self.cell_frames.get(cell_key)
            if frame:
                frame.configure(bg=bg)

    # =====================================================
    # 教师选择
    # =====================================================

    def select_teacher(self, teacher_id: str | None):
        if teacher_id and self.selected_teacher_id == teacher_id:
            self.selected_teacher_id = None
        else:
            self.selected_teacher_id = teacher_id

        self._sync_teacher_list_selection()
        self.refresh_colors_only()
        self._update_status_summary()

    def clear_selection(self):
        self.selected_teacher_id = None
        self._sync_teacher_list_selection()
        self.refresh_colors_only()
        self._update_status_summary()

    def _on_teacher_list_select(self, event):
        sel = self.teacher_listbox.curselection()
        if not sel:
            return

        idx = sel[0]
        teachers = getattr(self.engine.bundle, "teachers", [])
        if 0 <= idx < len(teachers):
            self.select_teacher(teachers[idx].id)

    def _on_cell_left_click(self, event, cell_key):
        """
        左键按下：
        - 先记录为拖拽候选
        - 若释放时未移动，则视为点击
        """
        info = self.cell_infos.get(cell_key)
        if not info:
            return

        teacher_id = info.get("teacher_id") or ""
        if not teacher_id:
            # 空位不作为拖拽源，点击空位则清除高亮
            self.clear_selection()
            self._cleanup_drag_state()
            return

        self.drag_pending = True
        self.dragging = False
        self.drag_source_cell = cell_key
        self.drag_source_teacher_id = teacher_id
        self.drag_hover_cell = None
        self.drag_hover_teacher_id = None
        self.drag_hover_valid = False
        self.drag_start_x = self.winfo_pointerx()
        self.drag_start_y = self.winfo_pointery()

    def _on_cell_right_click(self, event, cell_key):
        """
        右键清空该位置
        """
        info = self.cell_infos.get(cell_key)
        if not info or not info.get("teacher_id"):
            return

        ok, msg = self.engine.clear_position(info)
        if ok:
            self.refresh_all()
            self.status_label.config(
                text=f"已清空：{info['teacher_name']} / {info['room_name']} / {info['subject_name']} 第{info['slot_idx'] + 1}位"
            )
        else:
            messagebox.showwarning("清空失败", msg)

    def _on_cell_enter(self, event, cell_key):
        if not self.dragging:
            return
        self._update_drag_hover_from_cell(cell_key)

    def _on_cell_leave(self, event, cell_key):
        # 留空，真正的预览由全局 motion 更新
        pass

    # =====================================================
    # 拖拽逻辑
    # =====================================================

    def _start_drag_if_needed(self, x_root, y_root):
        if not self.drag_pending or self.drag_source_cell is None:
            return

        dx = abs(x_root - self.drag_start_x)
        dy = abs(y_root - self.drag_start_y)

        if not self.dragging and max(dx, dy) >= self.THRESHOLD_DRAG:
            self.dragging = True
            self.status_label.config(text="拖拽中：鼠标经过可预览，松开即交换")
            self.refresh_colors_only()

    def _on_global_motion(self, event):
        if not self.drag_pending:
            return

        self._start_drag_if_needed(event.x_root, event.y_root)

        if not self.dragging:
            return

        self._update_drag_hover(event.x_root, event.y_root)

    def _on_global_release(self, event):
        if not self.drag_pending:
            return

        # 轻点：视为点击
        if not self.dragging:
            if self.drag_source_cell:
                info = self.cell_infos.get(self.drag_source_cell)
                if info and info.get("teacher_id"):
                    self.select_teacher(info["teacher_id"])
            self._cleanup_drag_state()
            return

        # 真正拖拽：执行交换 / 移动
        if self.drag_hover_valid and self.drag_source_cell and self.drag_hover_cell:
            source = self.cell_infos.get(self.drag_source_cell)
            target = self.cell_infos.get(self.drag_hover_cell)

            if source and target:
                ok, msg = self.engine.swap_teachers(
                    {
                        "room_id": source["room_id"],
                        "subject_code": source["subject_code"],
                        "slot_idx": source["slot_idx"],
                        "teacher_id": source["teacher_id"],
                    },
                    {
                        "room_id": target["room_id"],
                        "subject_code": target["subject_code"],
                        "slot_idx": target["slot_idx"],
                        "teacher_id": target["teacher_id"],
                    },
                )

                if ok:
                    keep_teacher = source["teacher_id"]
                    self.refresh_all()
                    self.selected_teacher_id = keep_teacher
                    self._sync_teacher_list_selection()
                    self.refresh_colors_only()

                    self.status_label.config(
                        text=f"交换成功：{source['teacher_name']} → {target['room_name']} / {target['subject_name']} 第{target['slot_idx'] + 1}位"
                    )
                else:
                    messagebox.showwarning("交换失败", msg)
                    self.refresh_colors_only()
        else:
            self.status_label.config(text="拖拽已取消或目标不可交换")

        self._cleanup_drag_state()
        self.refresh_colors_only()

    def _update_drag_hover(self, x_root, y_root):
        widget = self.winfo_containing(x_root, y_root)
        cell_key = self._get_cell_key_from_widget(widget)

        if cell_key is None:
            self._clear_drag_hover()
            return

        self._update_drag_hover_from_cell(cell_key)

    def _update_drag_hover_from_cell(self, cell_key):
        """
        只有“可交换/可移动”的目标才高亮：
        - 目标空位：如果源老师能放过去，则高亮空位
        - 目标有老师：双方都能交换，则高亮目标老师的所有场次
        """
        info = self.cell_infos.get(cell_key)
        if not info:
            self._clear_drag_hover()
            return

        if cell_key == self.drag_source_cell:
            self._clear_drag_hover()
            return

        source = self.cell_infos.get(self.drag_source_cell)
        if not source or not source.get("teacher_id"):
            self._clear_drag_hover()
            return

        src_teacher_id = source["teacher_id"]
        src_room_id = source["room_id"]
        src_subject_code = source["subject_code"]
        src_cell = {
            "room_id": source["room_id"],
            "subject_code": source["subject_code"],
            "slot_idx": source["slot_idx"],
        }

        target_teacher_id = info.get("teacher_id") or ""
        target_room_id = info["room_id"]
        target_subject_code = info["subject_code"]
        target_cell = {
            "room_id": target_room_id,
            "subject_code": target_subject_code,
            "slot_idx": info["slot_idx"],
        }

        # 情况 1：空位，检查源老师是否可移动到此处
        if not target_teacher_id:
            ok, _ = self.engine.can_place_teacher(
                src_teacher_id,
                target_room_id,
                target_subject_code,
                exclude_cell=src_cell,
                mode="move",
            )
            if ok:
                self.drag_hover_cell = cell_key
                self.drag_hover_teacher_id = None
                self.drag_hover_valid = True
                self.refresh_colors_only()
            else:
                self._clear_drag_hover()
            return

        # 情况 2：目标有老师，检查是否双方可交换
        ok1, _ = self.engine.can_place_teacher(
            src_teacher_id,
            target_room_id,
            target_subject_code,
            exclude_cell=src_cell,
            mode="move",
        )
        ok2, _ = self.engine.can_place_teacher(
            target_teacher_id,
            src_room_id,
            src_subject_code,
            exclude_cell=target_cell,
            mode="move",
        )

        if ok1 and ok2:
            self.drag_hover_cell = cell_key
            self.drag_hover_teacher_id = target_teacher_id
            self.drag_hover_valid = True
            self.refresh_colors_only()
        else:
            self._clear_drag_hover()

    def _clear_drag_hover(self):
        changed = (
            self.drag_hover_cell is not None
            or self.drag_hover_teacher_id is not None
            or self.drag_hover_valid
        )
        self.drag_hover_cell = None
        self.drag_hover_teacher_id = None
        self.drag_hover_valid = False
        if changed:
            self.refresh_colors_only()

    def _cleanup_drag_state(self):
        self.drag_pending = False
        self.dragging = False
        self.drag_source_cell = None
        self.drag_source_teacher_id = None
        self.drag_start_x = 0
        self.drag_start_y = 0
        self._clear_drag_hover()

    def cancel_drag_operation(self):
        self._cleanup_drag_state()
        self.status_label.config(text="已取消拖拽")
        self.refresh_colors_only()

    def _get_cell_key_from_widget(self, widget):
        """
        从当前鼠标下 widget 向上查找所属单元格。
        """
        w = widget
        while w is not None:
            if w in self.widget_to_cell:
                return self.widget_to_cell[w]
            try:
                w = w.master
            except Exception:
                break
        return None

    # =====================================================
    # 生成排班 / 冲突
    # =====================================================

    def generate_arrangement(self):
        res = self.engine.generate_arrangement()
        self.refresh_all()

        if res.get("ok"):
            messagebox.showinfo(
                "生成成功",
                f"生成成功\n\n"
                f"已分配：{res.get('assigned', 0)}\n"
                f"空位：{res.get('empty', 0)}\n"
                f"最少：{res.get('min', 0)}\n"
                f"最多：{res.get('max', 0)}\n"
                f"平均：{res.get('avg', 0):.2f}",
            )
        else:
            messagebox.showwarning("生成失败", res.get("message", "未知错误"))

    def show_conflicts(self):
        conflicts = self.engine.get_conflicts()
        if not conflicts:
            messagebox.showinfo("冲突检查", "未发现冲突")
            return

        lines = []
        for c in conflicts:
            reason = "；".join(c["reasons"])
            lines.append(f"[{c['room']}] {c['subject']} 第{c['slot']}位 - {c['teacher']} -> {reason}")

        text = "\n".join(lines)

        win = tk.Toplevel(self)
        win.title("冲突详情")
        win.geometry("900x600")

        txt = tk.Text(win, wrap="word", font=("Microsoft YaHei", 10))
        txt.pack(side="left", fill="both", expand=True)

        sc = tk.Scrollbar(win, command=txt.yview)
        sc.pack(side="right", fill="y")
        txt.configure(yscrollcommand=sc.set)

        txt.insert("1.0", text)
        txt.configure(state="disabled")

    # =====================================================
    # 保存 / 打开
    # =====================================================

    def _save_to_storage_or_file(self, data):
        """
        优先尝试 storage，如果 storage 没有对应方法，就返回 False。
        """
        if self.storage is not None:
            for method_name in ("save", "save_data", "write", "dump"):
                if hasattr(self.storage, method_name):
                    try:
                        getattr(self.storage, method_name)(data)
                        return True
                    except Exception:
                        pass
        return False

    def _load_from_storage_or_file(self):
        """
        优先尝试 storage，如果 storage 没有对应方法，就返回 None。
        """
        if self.storage is not None:
            for method_name in ("load", "load_data", "read", "load_json"):
                if hasattr(self.storage, method_name):
                    try:
                        return getattr(self.storage, method_name)()
                    except Exception:
                        pass
        return None

    def save_json(self):
        data = self.engine.to_dict()

        # 先尝试 storage
        if self._save_to_storage_or_file(data):
            messagebox.showinfo("保存成功", "已保存到 storage")
            return

        # 否则弹出保存文件对话框
        path = filedialog.asksaveasfilename(
            title="保存项目",
            defaultextension=".json",
            filetypes=[("JSON 文件", "*.json")],
        )
        if not path:
            return

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            messagebox.showinfo("保存成功", f"已保存到：\n{path}")
        except Exception as e:
            messagebox.showerror("保存失败", str(e))

    def load_json(self):
        # 先尝试 storage
        loaded = self._load_from_storage_or_file()
        if loaded is not None:
            try:
                self.engine = ExamSchedulerEngine.from_dict(loaded)
                self._cleanup_drag_state()
                self.selected_teacher_id = None
                self.refresh_all()
                messagebox.showinfo("打开成功", "已从 storage 加载")
                return
            except Exception as e:
                messagebox.showerror("打开失败", str(e))
                return

        # 否则从文件打开
        path = filedialog.askopenfilename(
            title="打开项目",
            filetypes=[("JSON 文件", "*.json")],
        )
        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.engine = ExamSchedulerEngine.from_dict(data)
            self._cleanup_drag_state()
            self.selected_teacher_id = None
            self.refresh_all()
            messagebox.showinfo("打开成功", f"已加载：\n{path}")
        except Exception as e:
            messagebox.showerror("打开失败", str(e))

# =========================================================
# 兼容独立运行
# =========================================================

def main():
    root = tk.Tk()
    engine = ExamSchedulerEngine()
    ExamSchedulerUI(root, engine, None)
    root.mainloop()

if __name__ == "__main__":
    main()