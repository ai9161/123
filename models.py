from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any

@dataclass
class Teacher:
    id: str
    name: str
    teach_subject: str = "其他"
    limit: Optional[int] = None
    must_proctor_subjects: str = ""
    forbid_proctor_subjects: str = ""
    must_proctor_rooms: str = ""
    forbid_proctor_rooms: str = ""

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(data: Dict[str, Any]):
        limit = data.get("limit", None)
        try:
            if limit in ("", None):
                limit = None
            else:
                limit = int(limit)
        except Exception:
            limit = None

        return Teacher(
            id=str(data.get("id", "")),
            name=str(data.get("name", "")),
            teach_subject=str(data.get("teach_subject", "其他")),
            limit=limit,
            must_proctor_subjects=str(data.get("must_proctor_subjects", "")),
            forbid_proctor_subjects=str(data.get("forbid_proctor_subjects", "")),
            must_proctor_rooms=str(data.get("must_proctor_rooms", "")),
            forbid_proctor_rooms=str(data.get("forbid_proctor_rooms", ""))
        )

@dataclass
class Subject:
    code: str
    name: str

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(data: Dict[str, Any]):
        return Subject(
            code=str(data.get("code", "")),
            name=str(data.get("name", ""))
        )

@dataclass
class Room:
    id: int
    name: str

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(data: Dict[str, Any]):
        return Room(
            id=int(data.get("id", 0)),
            name=str(data.get("name", ""))
        )

@dataclass
class TimeSlot:
    id: int
    date: str
    start: str
    end: str
    subjects: List[Dict[str, str]] = field(default_factory=list)

    @property
    def full(self):
        return f"{self.date} {self.start}-{self.end}"

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(data: Dict[str, Any]):
        return TimeSlot(
            id=int(data.get("id", 0)),
            date=str(data.get("date", "")),
            start=str(data.get("start", "")),
            end=str(data.get("end", "")),
            subjects=data.get("subjects", []) or []
        )

@dataclass
class DataBundle:
    teachers: List[Teacher] = field(default_factory=list)
    subjects: List[Subject] = field(default_factory=list)
    rooms: List[Room] = field(default_factory=list)
    time_slots: List[TimeSlot] = field(default_factory=list)

    teacher_count_settings: Dict[str, int] = field(default_factory=dict)
    exam_matrix: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self):
        return {
            "teachers": [t.to_dict() for t in self.teachers],
            "exam_subjects": [s.to_dict() for s in self.subjects],
            "rooms": [r.to_dict() for r in self.rooms],
            "exam_schedule": [ts.to_dict() for ts in self.time_slots],
            "teacher_count_settings": self.teacher_count_settings,
            "exam_matrix": self.exam_matrix
        }

    @staticmethod
    def from_dict(data: Dict[str, Any]):
        teachers = [Teacher.from_dict(x) for x in data.get("teachers", [])]
        subjects = [Subject.from_dict(x) for x in data.get("exam_subjects", [])]
        rooms = [Room.from_dict(x) for x in data.get("rooms", [])]
        time_slots = [TimeSlot.from_dict(x) for x in data.get("exam_schedule", [])]

        settings = {}
        raw_settings = data.get("teacher_count_settings", {}) or {}
        for k, v in raw_settings.items():
            try:
                settings[str(k)] = int(v)
            except Exception:
                settings[str(k)] = 2

        exam_matrix = data.get("exam_matrix", []) or []

        return DataBundle(
            teachers=teachers,
            subjects=subjects,
            rooms=rooms,
            time_slots=time_slots,
            teacher_count_settings=settings,
            exam_matrix=exam_matrix
        )

def default_bundle() -> DataBundle:
    teacher_names = [
        "毛艳桂", "肖滕达", "何小红", "杜建波", "杨勤文", "刘文怡", "江卫兵", "叶必荣",
        "谢丽华", "曾玉濠", "鄢闪闪", "何苗", "肖明", "邹敏", "杨玲", "李军霞", "甘泽洲",
        "熊室华", "彭量波", "陈瑶", "巴玉兰", "何权", "杨进宏", "何凡书", "乔福春",
        "向旭烨", "姜丹妮", "张敏", "吴峰", "蔡杰", "张为为", "鄂闪", "曾应", "熊军华"
    ]

    subject_map = {
        "毛艳桂": "语文", "肖滕达": "语文", "何小红": "语文", "杜建波": "语文",
        "杨勤文": "数学", "刘文怡": "数学", "江卫兵": "数学", "叶必荣": "数学",
        "谢丽华": "数学", "曾玉濠": "数学", "鄢闪闪": "数学", "何苗": "英语",
        "肖明": "英语", "邹敏": "英语", "杨玲": "英语", "李军霞": "英语",
        "甘泽洲": "英语", "熊室华": "物理", "彭量波": "物理", "陈瑶": "物理",
        "巴玉兰": "政史", "何权": "政史", "杨进宏": "政史", "何凡书": "地生",
        "乔福春": "地生", "向旭烨": "语文", "姜丹妮": "英语", "张敏": "政史",
        "吴峰": "物理", "蔡杰": "数学", "张为为": "英语", "鄂闪": "数学",
        "曾应": "物理", "熊军华": "语文"
    }

    teachers = []
    for idx, name in enumerate(teacher_names):
        teachers.append(
            Teacher(
                id=f"t{idx + 1}",
                name=name,
                teach_subject=subject_map.get(name, "其他"),
                limit=None
            )
        )

    subjects = [
        Subject(code="语文", name="语文"),
        Subject(code="数学", name="数学"),
        Subject(code="英语", name="英语"),
        Subject(code="物理", name="物理"),
        Subject(code="地生", name="地生"),
        Subject(code="政史", name="政史"),
    ]

    time_slots = [
        TimeSlot(id=0, date="2024-01-15", start="09:00", end="11:00", subjects=[{"code": "语文", "name": "语文"}]),
        TimeSlot(id=1, date="2024-01-15", start="14:00", end="16:00", subjects=[{"code": "数学", "name": "数学"}]),
        TimeSlot(id=2, date="2024-01-16", start="09:00", end="11:00", subjects=[{"code": "英语", "name": "英语"}]),
        TimeSlot(id=3, date="2024-01-16", start="14:00", end="16:00", subjects=[{"code": "物理", "name": "物理"}]),
        TimeSlot(id=4, date="2024-01-17", start="09:00", end="11:00", subjects=[{"code": "地生", "name": "地生"}]),
        TimeSlot(id=5, date="2024-01-17", start="14:00", end="16:00", subjects=[{"code": "政史", "name": "政史"}]),
    ]

    rooms = [Room(id=i, name=f"第{i:02d}考室") for i in range(1, 9)]

    teacher_count_settings = {}
    for room in rooms:
        for sub in subjects:
            teacher_count_settings[f"{room.id}_{sub.code}"] = 2

    return DataBundle(
        teachers=teachers,
        subjects=subjects,
        rooms=rooms,
        time_slots=time_slots,
        teacher_count_settings=teacher_count_settings,
        exam_matrix=[]
    )