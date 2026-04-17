from __future__ import annotations

from dataclasses import dataclass, asdict
from copy import deepcopy
from typing import Dict, List, Optional, Tuple, Any, Set

# =========================================================
# 数据结构
# =========================================================

@dataclass
class TimeSlot:
    date: str
    start: str
    end: str
    subjects: List[Dict[str, Any]]

    def to_dict(self):
        return {
            "date": self.date,
            "start": self.start,
            "end": self.end,
            "subjects": deepcopy(self.subjects),
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            date=data.get("date", ""),
            start=data.get("start", ""),
            end=data.get("end", ""),
            subjects=deepcopy(data.get("subjects", [])),
        )

@dataclass
class ExamBundle:
    teachers: List[Any]
    subjects: List[Any]
    rooms: List[Any]
    time_slots: List[TimeSlot]
    exam_matrix: List[Dict[str, Any]]
    teacher_count_map: Dict[str, int]

    def to_dict(self):
        return {
            "teachers": [self._obj_to_dict(x) for x in self.teachers],
            "subjects": [self._obj_to_dict(x) for x in self.subjects],
            "rooms": [self._obj_to_dict(x) for x in self.rooms],
            "time_slots": [ts.to_dict() for ts in self.time_slots],
            "exam_matrix": deepcopy(self.exam_matrix),
            "teacher_count_map": deepcopy(self.teacher_count_map),
        }

    @classmethod
    def from_dict(cls, data):
        from models import Teacher, Subject, Room

        teachers = [Teacher(**x) if isinstance(x, dict) else x for x in data.get("teachers", [])]
        subjects = [Subject(**x) if isinstance(x, dict) else x for x in data.get("subjects", [])]
        rooms = [Room(**x) if isinstance(x, dict) else x for x in data.get("rooms", [])]
        time_slots = [TimeSlot.from_dict(x) if isinstance(x, dict) else x for x in data.get("time_slots", [])]
        exam_matrix = deepcopy(data.get("exam_matrix", []))
        teacher_count_map = deepcopy(data.get("teacher_count_map", {}))

        return cls(
            teachers=teachers,
            subjects=subjects,
            rooms=rooms,
            time_slots=time_slots,
            exam_matrix=exam_matrix,
            teacher_count_map=teacher_count_map,
        )

    @staticmethod
    def _obj_to_dict(obj):
        if hasattr(obj, "__dict__"):
            try:
                return asdict(obj)
            except Exception:
                return dict(obj.__dict__)
        return deepcopy(obj)

# =========================================================
# 引擎
# =========================================================

class ExamSchedulerEngine:
    def __init__(self, bundle: Optional[Any] = None):
        """
        bundle 兼容：
        - 新版 ExamBundle
        - 旧版 DataBundle
        - dict
        """
        if bundle is None:
            self.bundle = ExamBundle(
                teachers=[],
                subjects=[],
                rooms=[],
                time_slots=[],
                exam_matrix=[],
                teacher_count_map={},
            )
        elif isinstance(bundle, dict):
            self.bundle = ExamBundle.from_dict(bundle)
        else:
            self.bundle = bundle

        self._ensure_bundle_compat()

        self.teacher_map: Dict[str, Any] = {}
        self.subject_map: Dict[str, Any] = {}
        self.room_map: Dict[Any, Any] = {}
        self._subject_index_map: Dict[str, int] = {}

        self.refresh()

    # -----------------------------------------------------
    # 兼容旧 bundle
    # -----------------------------------------------------

    def _ensure_bundle_compat(self):
        """
        兼容旧版 DataBundle / 旧保存数据：
        - teachers
        - subjects
        - rooms
        - time_slots
        - exam_matrix
        - teacher_count_map
        """
        for attr, default in [
            ("teachers", []),
            ("subjects", []),
            ("rooms", []),
            ("time_slots", []),
            ("exam_matrix", []),
        ]:
            if not hasattr(self.bundle, attr) or getattr(self.bundle, attr) is None:
                setattr(self.bundle, attr, default)

        if not hasattr(self.bundle, "teacher_count_map") or getattr(self.bundle, "teacher_count_map") is None:
            setattr(self.bundle, "teacher_count_map", {})

    # -----------------------------------------------------
    # 序列化
    # -----------------------------------------------------

    def to_dict(self):
        if hasattr(self.bundle, "to_dict"):
            try:
                return self.bundle.to_dict()
            except Exception:
                pass

        # 兜底：按属性手工拼
        self._ensure_bundle_compat()
        return {
            "teachers": [self._obj_to_dict(x) for x in self.bundle.teachers],
            "subjects": [self._obj_to_dict(x) for x in self.bundle.subjects],
            "rooms": [self._obj_to_dict(x) for x in self.bundle.rooms],
            "time_slots": [self._time_slot_to_dict(ts) for ts in self.bundle.time_slots],
            "exam_matrix": deepcopy(self.bundle.exam_matrix),
            "teacher_count_map": deepcopy(self.bundle.teacher_count_map),
        }

    @classmethod
    def from_dict(cls, data):
        return cls(ExamBundle.from_dict(data))

    @staticmethod
    def _obj_to_dict(obj):
        if hasattr(obj, "__dict__"):
            try:
                return asdict(obj)
            except Exception:
                return dict(obj.__dict__)
        return deepcopy(obj)

    @staticmethod
    def _time_slot_to_dict(ts):
        if hasattr(ts, "to_dict"):
            try:
                return ts.to_dict()
            except Exception:
                pass
        if hasattr(ts, "__dict__"):
            try:
                return dict(ts.__dict__)
            except Exception:
                pass
        return deepcopy(ts)

    # -----------------------------------------------------
    # 基础刷新
    # -----------------------------------------------------

    def invalidate_cache(self):
        # 预留接口，UI 里可以直接调用
        pass

    def refresh(self):
        self._ensure_bundle_compat()

        self.teacher_map = {t.id: t for t in self.bundle.teachers}
        self.subject_map = {s.code: s for s in self.bundle.subjects}
        self.room_map = {r.id: r for r in self.bundle.rooms}
        self._subject_index_map = {s.code: idx for idx, s in enumerate(self.bundle.subjects)}

        self._ensure_exam_matrix()
        self._normalize_time_slots()

    # -----------------------------------------------------
    # 工具
    # -----------------------------------------------------

    @staticmethod
    def _split_text(text: Any) -> Set[str]:
        if text is None:
            return set()
        if isinstance(text, (list, tuple, set)):
            return {str(x).strip() for x in text if str(x).strip()}

        s = str(text).strip()
        if not s:
            return set()

        for ch in ["，", "、", "；", ";", "/", "|", "\n", "\t"]:
            s = s.replace(ch, ",")
        return {x.strip() for x in s.split(",") if x.strip()}

    def _teacher_limit_value(self, teacher) -> int:
        limit = getattr(teacher, "limit", None)
        if limit in (None, "", 0):
            return 999999
        try:
            return int(limit)
        except Exception:
            return 999999

    def get_teacher_limit(self, teacher) -> int:
        return self._teacher_limit_value(teacher)

    def get_teacher_name(self, teacher_id: str) -> str:
        t = self.teacher_map.get(teacher_id)
        return t.name if t else ""

    def get_subject(self, subject_code: str):
        return self.subject_map.get(subject_code)

    def get_room(self, room_id: Any):
        return self.room_map.get(room_id)

    def get_slot_id(self, subject_code: str) -> int:
        """
        优先按 time_slots 查找；
        若没有设置 time_slots，则退化为 subjects 顺序索引。
        """
        self._ensure_bundle_compat()

        for idx, ts in enumerate(self.bundle.time_slots):
            subjects = getattr(ts, "subjects", []) or []
            for item in subjects:
                if item.get("code") == subject_code:
                    return idx

        return self._subject_index_map.get(subject_code, -1)

    def _normalize_time_slots(self):
        # 保留接口，当前不做强制修正
        pass

    # -----------------------------------------------------
    # exam_matrix 维护
    # -----------------------------------------------------

    def _default_count_for(self, room_id, subject_code) -> int:
        count_map = getattr(self.bundle, "teacher_count_map", {}) or {}
        return int(count_map.get(f"{room_id}|{subject_code}", 2))

    def _ensure_exam_matrix(self):
        """
        exam_matrix 结构：
        [
            {
                "room_id": 1,
                "slots": {
                    "语文": ["t1", "", ...],
                    "数学": ["", "", ...],
                }
            }
        ]
        """
        self._ensure_bundle_compat()

        existing = {}
        for item in self.bundle.exam_matrix:
            rid = item.get("room_id")
            existing[rid] = item

        new_matrix = []
        subject_codes = [s.code for s in self.bundle.subjects]

        for room in self.bundle.rooms:
            if room.id in existing:
                row = existing[room.id]
            else:
                row = {"room_id": room.id, "slots": {}}

            new_slots = {}
            old_slots = row.get("slots", {})

            for subject_code in subject_codes:
                count = self._default_count_for(room.id, subject_code)
                old_arr = list(old_slots.get(subject_code, []))

                if len(old_arr) < count:
                    old_arr.extend([""] * (count - len(old_arr)))
                elif len(old_arr) > count:
                    old_arr = old_arr[:count]

                new_slots[subject_code] = old_arr

            new_matrix.append({"room_id": room.id, "slots": new_slots})

        self.bundle.exam_matrix = new_matrix

    def set_teacher_count(self, room_id, subject_code, count: int):
        if count < 1:
            count = 1

        self._ensure_bundle_compat()
        self.bundle.teacher_count_map[f"{room_id}|{subject_code}"] = count
        self._ensure_exam_matrix()

    # -----------------------------------------------------
    # 新增数据
    # -----------------------------------------------------

    def add_teacher(self, teacher):
        self._ensure_bundle_compat()
        self.bundle.teachers.append(teacher)
        self.refresh()

    def add_subject(self, subject):
        self._ensure_bundle_compat()
        self.bundle.subjects.append(subject)
        self.refresh()

    def add_room(self, room):
        self._ensure_bundle_compat()
        self.bundle.rooms.append(room)
        self.refresh()

    # -----------------------------------------------------
    # 工作量 / 排班行
    # -----------------------------------------------------

    def compute_workload(self) -> Dict[str, int]:
        self._ensure_bundle_compat()

        workload = {t.id: 0 for t in self.bundle.teachers}
        for item in self.bundle.exam_matrix:
            for _, arr in item.get("slots", {}).items():
                for teacher_id in arr:
                    if teacher_id:
                        workload[teacher_id] = workload.get(teacher_id, 0) + 1
        return workload

    def get_schedule_rows(self):
        self._ensure_bundle_compat()

        rows = []
        for item in self.bundle.exam_matrix:
            room = self.get_room(item["room_id"])
            if not room:
                continue

            for subject_code, arr in item.get("slots", {}).items():
                subject = self.get_subject(subject_code)
                if not subject:
                    continue

                slot_id = self.get_slot_id(subject_code)
                if slot_id != -1 and slot_id < len(self.bundle.time_slots):
                    ts = self.bundle.time_slots[slot_id]
                    date = getattr(ts, "date", "")
                    start = getattr(ts, "start", "")
                    end = getattr(ts, "end", "")
                    time_text = f"{date} {start}-{end}".strip()
                else:
                    time_text = subject.name

                rows.append(
                    {
                        "room_id": room.id,
                        "room_name": room.name,
                        "subject_code": subject.code,
                        "subject_name": subject.name,
                        "time_text": time_text,
                        "teacher_names": [self.get_teacher_name(tid) if tid else "" for tid in arr],
                    }
                )
        return rows

    # -----------------------------------------------------
    # 单元格定位
    # -----------------------------------------------------

    def _find_cell_list(self, room_id, subject_code) -> Optional[List[str]]:
        self._ensure_bundle_compat()

        for item in self.bundle.exam_matrix:
            if item.get("room_id") == room_id:
                return item.get("slots", {}).get(subject_code)
        return None

    @staticmethod
    def _same_cell(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
        return (
            a.get("room_id") == b.get("room_id")
            and a.get("subject_code") == b.get("subject_code")
            and a.get("slot_idx") == b.get("slot_idx")
        )

    # -----------------------------------------------------
    # 可放置规则
    # -----------------------------------------------------

    def can_place_teacher(
        self,
        teacher_id: str,
        room_id,
        subject_code: str,
        exclude_cell: Optional[Dict[str, Any]] = None,
        exclude_slot: Optional[int] = None,
        mode: str = "move",   # move / copy
    ) -> Tuple[bool, str]:
        """
        mode:
          - move: 拖曳/交换时使用，通常不因为“上限”拦截
          - copy: 粘贴/复制时使用，严格按上限检查

        exclude_cell:
          - 用于拖曳/交换时，忽略源单元格自身造成的冲突

        exclude_slot:
          - 兼容旧调用
        """
        self._ensure_bundle_compat()

        teacher = self.teacher_map.get(teacher_id)
        if not teacher:
            return False, "教师不存在"

        room = self.get_room(room_id)
        if not room:
            return False, "考室不存在"

        subject = self.get_subject(subject_code)
        if not subject:
            return False, "科目不存在"

        # 必/禁规则
        must_subjects = self._split_text(getattr(teacher, "must_proctor_subjects", ""))
        forbid_subjects = self._split_text(getattr(teacher, "forbid_proctor_subjects", ""))
        must_rooms = self._split_text(getattr(teacher, "must_proctor_rooms", ""))
        forbid_rooms = self._split_text(getattr(teacher, "forbid_proctor_rooms", ""))

        if must_subjects and subject.code not in must_subjects and subject.name not in must_subjects:
            return False, f"{teacher.name} 只可监考指定科目"
        if forbid_subjects and (subject.code in forbid_subjects or subject.name in forbid_subjects):
            return False, f"{teacher.name} 不能监考该科目"
        if must_rooms and str(room.id) not in must_rooms and room.name not in must_rooms:
            return False, f"{teacher.name} 只可在指定考室监考"
        if forbid_rooms and (str(room.id) in forbid_rooms or room.name in forbid_rooms):
            return False, f"{teacher.name} 不能在该考室监考"

        # 目标位置是否存在
        cell_list = self._find_cell_list(room_id, subject_code)
        if cell_list is None:
            return False, "目标位置不存在"

        # 同一时间段不允许重复监考
        target_slot_id = self.get_slot_id(subject_code)
        if target_slot_id == -1:
            target_slot_id = self._subject_index_map.get(subject_code, -1)

        if target_slot_id != -1:
            for item in self.bundle.exam_matrix:
                current_room_id = item.get("room_id")
                for s_code, arr in item.get("slots", {}).items():
                    slot_id = self.get_slot_id(s_code)
                    if slot_id == -1:
                        slot_id = self._subject_index_map.get(s_code, -1)

                    if slot_id != target_slot_id:
                        continue

                    for idx, tid in enumerate(arr):
                        if tid != teacher_id:
                            continue

                        current_cell = {
                            "room_id": current_room_id,
                            "subject_code": s_code,
                            "slot_idx": idx,
                        }

                        if exclude_cell and self._same_cell(current_cell, exclude_cell):
                            continue

                        if exclude_slot is not None:
                            if current_room_id == room_id and s_code == subject_code and idx == exclude_slot:
                                continue

                        return False, f"{teacher.name} 在该时间段已有监考任务"

        # 上限检查：copy 严格检查，move 默认不拦截
        if mode == "copy":
            workload = self.compute_workload()
            cnt = workload.get(teacher_id, 0)
            limit = self.get_teacher_limit(teacher)
            if cnt >= limit:
                return False, f"{teacher.name} 已达到监考上限"

        return True, "可放置"

    # -----------------------------------------------------
    # 交换 / 移动 / 清空
    # -----------------------------------------------------

    def swap_teachers(self, source_cell: Dict[str, Any], target_cell: Dict[str, Any]) -> Tuple[bool, str]:
        self._ensure_bundle_compat()

        if not source_cell or not target_cell:
            return False, "源或目标单元格为空"

        if self._same_cell(source_cell, target_cell):
            return False, "源目标相同"

        source_list = self._find_cell_list(source_cell["room_id"], source_cell["subject_code"])
        target_list = self._find_cell_list(target_cell["room_id"], target_cell["subject_code"])
        if source_list is None or target_list is None:
            return False, "单元格不存在"

        if not (0 <= source_cell["slot_idx"] < len(source_list)):
            return False, "源位置越界"
        if not (0 <= target_cell["slot_idx"] < len(target_list)):
            return False, "目标位置越界"

        source_teacher_id = source_list[source_cell["slot_idx"]]
        target_teacher_id = target_list[target_cell["slot_idx"]]

        if not source_teacher_id:
            return False, "源单元格为空"

        ok1, msg1 = self.can_place_teacher(
            source_teacher_id,
            target_cell["room_id"],
            target_cell["subject_code"],
            exclude_cell=source_cell,
            mode="move",
        )
        if not ok1:
            return False, msg1

        if target_teacher_id:
            ok2, msg2 = self.can_place_teacher(
                target_teacher_id,
                source_cell["room_id"],
                source_cell["subject_code"],
                exclude_cell=target_cell,
                mode="move",
            )
            if not ok2:
                return False, msg2

        # 执行交换 / 移动
        if target_teacher_id:
            source_list[source_cell["slot_idx"]] = target_teacher_id
            target_list[target_cell["slot_idx"]] = source_teacher_id
        else:
            target_list[target_cell["slot_idx"]] = source_teacher_id
            source_list[source_cell["slot_idx"]] = ""

        self.invalidate_cache()
        self.refresh()
        return True, "交换成功"

    def clear_position(self, cell_info: Dict[str, Any]) -> Tuple[bool, str]:
        self._ensure_bundle_compat()

        cell_list = self._find_cell_list(cell_info["room_id"], cell_info["subject_code"])
        if cell_list is None:
            return False, "单元格不存在"
        if not (0 <= cell_info["slot_idx"] < len(cell_list)):
            return False, "位置越界"

        cell_list[cell_info["slot_idx"]] = ""
        self.invalidate_cache()
        self.refresh()
        return True, "已清空"

    # -----------------------------------------------------
    # 冲突检测
    # -----------------------------------------------------

    def get_conflicts(self) -> List[Dict[str, Any]]:
        """
        返回格式示例：
        [
            {
                "room": "第01考室",
                "subject": "语文",
                "slot": 1,
                "teacher": "张三",
                "reasons": ["同一时间重复监考", "超过上限"]
            }
        ]
        """
        self._ensure_bundle_compat()

        records = []

        # 收集所有任务
        for item in self.bundle.exam_matrix:
            room = self.get_room(item.get("room_id"))
            room_name = room.name if room else str(item.get("room_id"))

            for subject_code, arr in item.get("slots", {}).items():
                subject = self.get_subject(subject_code)
                subject_name = subject.name if subject else subject_code

                for idx, teacher_id in enumerate(arr):
                    if not teacher_id:
                        continue

                    teacher = self.teacher_map.get(teacher_id)
                    teacher_name = teacher.name if teacher else teacher_id

                    reasons = []

                    if not teacher:
                        reasons.append("教师不存在")
                    else:
                        must_subjects = self._split_text(getattr(teacher, "must_proctor_subjects", ""))
                        forbid_subjects = self._split_text(getattr(teacher, "forbid_proctor_subjects", ""))
                        must_rooms = self._split_text(getattr(teacher, "must_proctor_rooms", ""))
                        forbid_rooms = self._split_text(getattr(teacher, "forbid_proctor_rooms", ""))

                        if must_subjects and subject_code not in must_subjects and subject_name not in must_subjects:
                            reasons.append("不符合必监考科目")
                        if forbid_subjects and (subject_code in forbid_subjects or subject_name in forbid_subjects):
                            reasons.append("命中禁监考科目")
                        if must_rooms and str(item.get("room_id")) not in must_rooms and room_name not in must_rooms:
                            reasons.append("不符合必监考考室")
                        if forbid_rooms and (str(item.get("room_id")) in forbid_rooms or room_name in forbid_rooms):
                            reasons.append("命中禁监考考室")

                    records.append(
                        {
                            "room": room_name,
                            "subject": subject_name,
                            "slot": idx + 1,
                            "teacher_id": teacher_id,
                            "teacher": teacher_name,
                            "subject_code": subject_code,
                            "room_id": item.get("room_id"),
                            "slot_idx": idx,
                            "reasons": reasons,
                        }
                    )

        # 同一时间重复监考
        by_teacher_and_slot: Dict[Tuple[str, int], List[int]] = {}
        for i, rec in enumerate(records):
            slot_id = self.get_slot_id(rec["subject_code"])
            if slot_id == -1:
                slot_id = self._subject_index_map.get(rec["subject_code"], -1)
            key = (rec["teacher_id"], slot_id)
            by_teacher_and_slot.setdefault(key, []).append(i)

        for _, idx_list in by_teacher_and_slot.items():
            if len(idx_list) > 1:
                for i in idx_list:
                    if "同一时间重复监考" not in records[i]["reasons"]:
                        records[i]["reasons"].append("同一时间重复监考")

        # 超上限
        workload = self.compute_workload()
        for teacher_id, count in workload.items():
            teacher = self.teacher_map.get(teacher_id)
            if not teacher:
                continue
            limit = self.get_teacher_limit(teacher)
            if count > limit:
                for rec in records:
                    if rec["teacher_id"] == teacher_id:
                        if "超过上限" not in rec["reasons"]:
                            rec["reasons"].append("超过上限")

        return [r for r in records if r["reasons"]]

    # -----------------------------------------------------
    # 生成排班
    # -----------------------------------------------------

    def _clear_all_assignments(self):
        self._ensure_bundle_compat()

        for item in self.bundle.exam_matrix:
            for _, arr in item.get("slots", {}).items():
                for i in range(len(arr)):
                    arr[i] = ""

    def generate_arrangement(self) -> Dict[str, Any]:
        """
        简单贪心：
        - 先清空
        - 按工作量最少优先
        - 尽量避免同时间重复
        """
        self._ensure_bundle_compat()

        if not self.bundle.teachers or not self.bundle.rooms or not self.bundle.subjects:
            return {"ok": False, "message": "教师/考室/科目不足"}

        self._ensure_exam_matrix()
        self._clear_all_assignments()

        workload = {t.id: 0 for t in self.bundle.teachers}
        assigned = 0
        empty = 0

        used_in_slot: Dict[int, Set[str]] = {}

        for item in self.bundle.exam_matrix:
            room_id = item.get("room_id")

            for subject_code, arr in item.get("slots", {}).items():
                slot_id = self.get_slot_id(subject_code)
                if slot_id == -1:
                    slot_id = self._subject_index_map.get(subject_code, -1)

                if slot_id not in used_in_slot:
                    used_in_slot[slot_id] = set()

                for idx in range(len(arr)):
                    chosen = None

                    candidates = sorted(self.bundle.teachers, key=lambda t: workload.get(t.id, 0))

                    for teacher in candidates:
                        if teacher.id in used_in_slot[slot_id]:
                            continue

                        ok, _ = self.can_place_teacher(
                            teacher.id,
                            room_id,
                            subject_code,
                            exclude_cell=None,
                            mode="copy",
                        )
                        if ok:
                            chosen = teacher
                            break

                    if chosen:
                        arr[idx] = chosen.id
                        workload[chosen.id] = workload.get(chosen.id, 0) + 1
                        used_in_slot[slot_id].add(chosen.id)
                        assigned += 1
                    else:
                        arr[idx] = ""
                        empty += 1

        self.invalidate_cache()
        self.refresh()

        values = list(workload.values()) if workload else [0]
        min_w = min(values) if values else 0
        max_w = max(values) if values else 0
        avg_w = sum(values) / len(values) if values else 0

        return {
            "ok": True,
            "message": "生成成功",
            "assigned": assigned,
            "empty": empty,
            "min": min_w,
            "max": max_w,
            "avg": avg_w,
        }