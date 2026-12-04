"""
FrostFlow WMS — Core Domain Store (D1-D8) implementing all Inbound, Inventory, Outbound,
and MIS/Admin functional & non-functional requirements.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date, datetime, timedelta
import hashlib
import re
import secrets
import threading
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from qr_util import generate_qr_svg


def _extract_qr_identifier(raw: str) -> str:
    """Extract primary code from raw code, QR URL (/qr?type=...&code=...), or multiline QR text."""
    text = (raw or "").strip()
    if not text:
        return ""
    m_url = re.search(r"[?&]code=([^&\s]+)", text, re.I)
    if m_url:
        return m_url.group(1).strip()
    for line in text.splitlines():
        m = re.match(r"^(?:Ma lo|Ma QR|O ke|Ma van don|ASN)\s*:\s*(.+)$", line.strip(), re.I)
        if m:
            val = m.group(1).strip().split("|")[0].strip()
            if val:
                return val
    return text


# ---------------------------------------------------------------------------
# Security & Password Hashing (NFR-MIS-08)
# ---------------------------------------------------------------------------
def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, hex_dk = stored_hash.split("$", 1)
    except ValueError:
        return False
    expected = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return secrets.compare_digest(expected, hex_dk)


ROLE_LABELS = {
    "admin": "Quản trị viên",
    "manager": "Quản lý kho",
    "receiver": "NV nhận hàng",
    "qc": "NV QC",
    "putaway": "NV cất hàng",
    "picker": "NV lấy hàng",
    "packer": "NV đóng gói",
    "outbound": "NV xuất kho",
    "auditor": "NV kiểm kê",
    "accountant": "Kế toán kho",
    "director": "Ban Giám đốc",
}


# ---------------------------------------------------------------------------
# Data Models (D1 - D8)
# ---------------------------------------------------------------------------
@dataclass
class UserAccount:
    id: str
    username: str
    full_name: str
    email: str
    role: str
    password_hash: str
    status: str = "active"  # active | locked
    assigned_zones: List[str] = field(default_factory=lambda: ["A", "B", "C"])


@dataclass
class SessionInfo:
    token: str
    user_id: str
    username: str
    role: str
    created_at: datetime
    last_activity: datetime


@dataclass
class SKU:
    sku_code: str
    name: str
    unit: str
    food_group: str  # thit_song | hai_san_song | thuc_pham_chin | sua_che_pham | rau_cu_qua | nang_mui
    temp_min: float
    temp_max: float
    shelf_life_days: int
    near_expiry_days: int = 7
    safety_stock_kg: float = 500.0
    abc_class: str = "A"  # A | B | C
    outbound_freq: int = 10
    active: bool = True


@dataclass
class Zone:
    id: str
    name: str
    storage_type: str  # dong_sau | kho_mat | rau_cu | thuy_hai_san
    description: str
    target_temp: float
    temp_min: float
    temp_max: float
    current_temp: float
    avg_putaway_sec: float = 95.0
    avg_pick_sec: float = 110.0
    temp_anomaly_count: int = 0


@dataclass
class BinLocation:
    id: str
    zone_id: str
    row_num: int
    level_num: int  # 1 = Tầng thấp (nặng), 2 = Tầng cao (nhẹ)
    col_num: int
    door_distance: int  # 1 (gần cửa nhất) .. 4 (xa cửa)
    max_weight_kg: float  # 0 => chưa khai báo sức chứa (hiển thị xám trên Heatmap)
    max_volume_m3: float  # 0 => chưa khai báo sức chứa
    status: str = "available"  # available | reserved | occupied | full | quarantine
    adjacent_ids: List[str] = field(default_factory=list)
    current_temp: float = -18.0
    qr_code: str = ""
    quarantine_reason: str = ""


@dataclass
class ASNRecord:
    id: str
    asn_code: str
    supplier: str
    sku_code: str
    expected_weight_kg: float
    expected_pallets: int
    pallet_volume_m3: float
    expiry_date: str
    req_temp_min: float
    req_temp_max: float
    lot_code: str
    status: str = "pending_receive"  # pending_receive | matched_wait_qc | discrepancy_wait_qc | rejected | qc_passed | quarantined | putaway_done
    received_weight_kg: float = 0.0
    discrepancy_note: str = ""
    qc_temp: Optional[float] = None
    qc_result: str = ""  # Đạt | Không đạt
    defect_type: str = ""
    defect_scope: str = ""  # cuc_bo | toan_phan
    defect_weight_kg: float = 0.0
    defect_note: str = ""
    exception_decision: str = ""  # tra_ncc | tai_kiem | tieu_huy | chuyen_khu | cho | tu_choi
    created_at: str = ""
    qr_reprint_count: int = 0


@dataclass
class InventoryLot:
    id: str
    lot_code: str
    sku_code: str
    bin_id: str
    weight_kg: float
    volume_m3: float
    pallets: int
    inbound_date: str
    expiry_date: str
    supplier: str
    status: str = "normal"  # normal | near_expiry | expired | quarantined | disposed | inactive
    last_counted_at: str = ""


@dataclass
class Reservation:
    bin_id: str
    lot_ref: str  # ASN id or Lot id
    user_id: str
    username: str
    reserved_at: datetime
    expires_at: datetime


@dataclass
class OutboundOrder:
    id: str
    order_code: str
    customer_name: str
    customer_contact: str  # email/phone
    sku_code: str
    requested_weight_kg: float
    assigned_lots: List[Dict[str, Any]] = field(default_factory=list)
    wave_id: str = ""
    status: str = "pending"  # pending | fefo_assigned | picked | packed | handed_over | shipped
    tracking_code: str = ""
    driver_name: str = ""
    driver_signature: str = ""
    handover_actual_kg: float = 0.0
    notified_customer: bool = False
    created_at: str = ""
    shipped_at: str = ""


@dataclass
class CycleCountTask:
    id: str
    bin_id: str
    sku_code: str
    lot_id: str
    lot_code: str
    abc_class: str
    system_weight_kg: float  # hidden during blind count
    actual_weight_kg: Optional[float] = None
    diff_kg: float = 0.0
    diff_pct: float = 0.0
    reason: str = ""
    status: str = "pending"  # pending | matched | pending_approval | approved | rejected
    created_at: str = ""


@dataclass
class DisposalRequest:
    id: str
    lot_id: str
    lot_code: str
    sku_code: str
    sku_name: str
    bin_id: str
    weight_kg: float
    inbound_date: str
    expiry_date: str
    reason: str  # Quá hạn sử dụng | Hư hỏng nhiệt độ | Hư hỏng bao bì
    witnesses: str
    status: str = "pending"  # pending | approved | rejected
    created_at: str = ""
    approved_by: str = ""


@dataclass
class TransferOrder:
    id: str
    lot_id: str
    lot_code: str
    sku_name: str
    from_bin: str
    to_bin: str
    weight_kg: float
    status: str = "pending"  # pending | completed
    created_at: str = ""


@dataclass
class AuditEntry:
    id: str
    timestamp: str
    user_id: str
    username: str
    role: str
    module: str
    action: str
    target_id: str
    detail: str


@dataclass
class TempRecord:
    timestamp: str
    zone_id: str
    temp_c: float
    in_range: bool
    source: str  # auto_sim | admin_demo


# ---------------------------------------------------------------------------
# Main Store Class
# ---------------------------------------------------------------------------
class FrostFlowStore:
    """Thread-safe in-memory store for all FrostFlow WMS modules and data stores D1-D8."""

    REF_DATE = date(2026, 11, 25)

    def __init__(self) -> None:
        self._global_lock = threading.RLock()
        self._row_locks: Dict[str, threading.RLock] = {}

        # D1
        self.asns: Dict[str, ASNRecord] = {}
        # D2
        self.lots: Dict[str, InventoryLot] = {}
        # D3
        self.orders: Dict[str, OutboundOrder] = {}
        self.waves: Dict[str, Dict[str, Any]] = {}
        self.notifications_log: List[Dict[str, str]] = []
        # D4
        self.skus: Dict[str, SKU] = {}
        self.food_groups: Dict[str, str] = {
            "thit_song": "Thịt sống",
            "hai_san_song": "Thủy hải sản sống",
            "thuc_pham_chin": "Thực phẩm chín / Ăn liền",
            "sua_che_pham": "Sữa & Chế phẩm sữa",
            "rau_cu_qua": "Rau củ quả tươi",
            "nang_mui": "Thực phẩm / Gia vị nặng mùi",
        }
        self.incompatibility_matrix: Dict[str, Set[str]] = {
            "thit_song": {"thuc_pham_chin", "sua_che_pham", "rau_cu_qua"},
            "hai_san_song": {"thuc_pham_chin", "sua_che_pham", "rau_cu_qua"},
            "thuc_pham_chin": {"thit_song", "hai_san_song", "nang_mui"},
            "sua_che_pham": {"thit_song", "hai_san_song", "nang_mui"},
            "rau_cu_qua": {"thit_song", "hai_san_song", "nang_mui"},
            "nang_mui": {"thuc_pham_chin", "sua_che_pham", "rau_cu_qua"},
        }
        # D5
        self.zones: Dict[str, Zone] = {}
        self.bins: Dict[str, BinLocation] = {}
        self.reservations: Dict[str, Reservation] = {}
        self.putaway_weights: Dict[str, int] = {
            "balance": 40,
            "door": 25,
            "level_weight": 20,
            "same_group": 15,
        }
        # D6
        self.users: Dict[str, UserAccount] = {}
        self.sessions: Dict[str, SessionInfo] = {}
        self.session_timeout_minutes: int = 15
        self.public_base_url: str = ""
        self.cycle_counts: Dict[str, CycleCountTask] = {}
        self.disposals: Dict[str, DisposalRequest] = {}
        self.transfers: Dict[str, TransferOrder] = {}
        # D7
        self.audit_logs: List[AuditEntry] = []
        # D8
        self.temp_history: List[TempRecord] = []
        self.acknowledged_alerts: Set[str] = set()
        self.avg_receiving_dock_sec: float = 145.0  # FR-MIS-14: dock-level receiving time
        self.bottleneck_thresholds: Dict[str, float] = {
            "fill_pct": 80.0,
            "ops_sec": 180.0,
            "temp_anomalies": 1,
        }
        today = date.today()
        def _prev_month(offset: int) -> str:
            y = today.year
            m = today.month - offset
            while m <= 0:
                m += 12
                y -= 1
            return f"{y:04d}-{m:02d}"

        self.monthly_disposal_history: List[Dict[str, Any]] = [
            {"month": _prev_month(4), "expired": 2, "temp_damage": 1},
            {"month": _prev_month(3), "expired": 1, "temp_damage": 2},
            {"month": _prev_month(2), "expired": 3, "temp_damage": 0},
            {"month": _prev_month(1), "expired": 1, "temp_damage": 1},
            {"month": _prev_month(0), "expired": 2, "temp_damage": 1},
        ]

        self._seed_all()

    def _get_row_lock(self, key: str) -> threading.RLock:
        with self._global_lock:
            if key not in self._row_locks:
                self._row_locks[key] = threading.RLock()
            return self._row_locks[key]

    def log_audit(self, user: Optional[UserAccount], module: str, action: str, target_id: str, detail: str) -> None:
        entry = AuditEntry(
            id=f"AUD-{uuid.uuid4().hex[:6].upper()}",
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            user_id=user.id if user else "SYSTEM",
            username=user.username if user else "system",
            role=user.role if user else "system",
            module=module,
            action=action,
            target_id=target_id,
            detail=detail,
        )
        self.audit_logs.insert(0, entry)

    # -----------------------------------------------------------------------
    # Seed Realistic Cold-Storage Data
    # -----------------------------------------------------------------------
    def _seed_all(self) -> None:
        # 1. Users (D6)
        demo_pw = hash_password("123456")
        seed_users = [
            UserAccount("U01", "admin", "Nguyễn Quản Trị", "admin@frostflow.vn", "admin", demo_pw),
            UserAccount("U02", "quanly", "Trần Quản Lý Kho", "manager@frostflow.vn", "manager", demo_pw),
            UserAccount("U03", "nhanhang", "Lê Văn Nhận", "receiver@frostflow.vn", "receiver", demo_pw),
            UserAccount("U04", "qc", "Phạm Thị QC", "qc@frostflow.vn", "qc", demo_pw),
            UserAccount("U05", "cathang", "Hoàng Văn Cất", "putaway@frostflow.vn", "putaway", demo_pw),
            UserAccount("U06", "layhang", "Đỗ Văn Lấy", "picker@frostflow.vn", "picker", demo_pw),
            UserAccount("U07", "donggoi", "Vũ Thị Đóng Gói", "packer@frostflow.vn", "packer", demo_pw),
            UserAccount("U08", "xuatkho", "Bùi Văn Xuất", "outbound@frostflow.vn", "outbound", demo_pw),
            UserAccount("U09", "kiemke", "Ngô Thị Kiểm Kê", "auditor@frostflow.vn", "auditor", demo_pw),
            UserAccount("U10", "ketoan", "Đặng Kế Toán", "accountant@frostflow.vn", "accountant", demo_pw),
            UserAccount("U11", "giamdoc", "Phan Giám Đốc", "director@frostflow.vn", "director", demo_pw),
        ]
        for u in seed_users:
            self.users[u.id] = u

        # 2. SKUs (D4) — Khớp dải nhiệt 3 vùng: Khu A (-25~-18), Khu B (0~4), Khu C (8~12)
        seed_skus = [
            SKU("SKU-BO-01", "Thịt bò Úc đông lạnh", "kg", "thit_song", -25.0, -18.0, 180, 7, 1000.0, "A", 42),
            SKU("SKU-HEO-02", "Sườn heo nhập khẩu", "kg", "thit_song", -25.0, -18.0, 120, 7, 900.0, "A", 35),
            SKU("SKU-GA-03", "Đùi gà góc tư Mỹ", "kg", "thit_song", -25.0, -18.0, 150, 7, 800.0, "B", 22),
            SKU("SKU-CHIN-04", "Xúc xích tiệt trùng ăn liền (DELI)", "kg", "thuc_pham_chin", 0.0, 4.0, 90, 7, 600.0, "B", 18),
            SKU("SKU-SUA-05", "Sữa tươi thanh trùng (DAIRY)", "kg", "sua_che_pham", 0.0, 4.0, 14, 5, 1100.0, "A", 50),
            SKU("SKU-PHOMAI-06", "Phô mai & Trứng tươi (EGGS)", "kg", "sua_che_pham", 0.0, 4.0, 120, 10, 700.0, "B", 20),
            SKU("SKU-RAU-07", "Xà lách thủy canh Đà Lạt", "kg", "rau_cu_qua", 8.0, 12.0, 10, 4, 500.0, "A", 48),
            SKU("SKU-TAO-08", "Táo Envy New Zealand", "kg", "rau_cu_qua", 8.0, 12.0, 60, 7, 800.0, "B", 24),
            SKU("SKU-TOM-09", "Tôm sú size 20 xuất khẩu", "kg", "hai_san_song", -25.0, -18.0, 240, 10, 900.0, "A", 38),
            SKU("SKU-CA-10", "Cá hồi Na Uy fillet", "kg", "hai_san_song", -25.0, -18.0, 180, 7, 1200.0, "A", 44),
            SKU("SKU-MAM-11", "Gia vị chế biến đóng hũ", "kg", "nang_mui", 8.0, 12.0, 365, 15, 300.0, "C", 6),
        ]
        for s in seed_skus:
            self.skus[s.sku_code] = s

        # 3. Zones & Bins (D5) - 3 Vùng nhiệt: A (2 dãy), B (3 dãy), C (2 dãy)
        zones = [
            Zone("A", "Khu A — Đông lạnh", "dong_lanh", "FROZEN FOODS, SEAFOOD, thịt đông (-25°C ~ -18°C)", -21.0, -25.0, -18.0, -20.4, 115.0, 130.0, 0),
            Zone("B", "Khu B — Lạnh", "lanh", "DAIRY, DELI, EGGS, thịt tươi (0°C ~ 4°C)", 2.0, 0.0, 4.0, 4.8, 210.0, 195.0, 2),
            Zone("C", "Khu C — Mát", "mat", "PRODUCE — Rau củ quả (8°C ~ 12°C)", 10.0, 8.0, 12.0, 9.6, 88.0, 96.0, 0),
        ]
        today = date.today()
        now = datetime.now()
        ym = today.strftime("%y%m")
        def _d(days: int) -> str:
            return (today + timedelta(days=days)).isoformat()
        def _ts(hours: int = 0, mins: int = 0) -> str:
            return (now + timedelta(hours=hours, minutes=mins)).strftime("%Y-%m-%d %H:%M")

        for z in zones:
            self.zones[z.id] = z
            self.temp_history.append(TempRecord((now - timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S"), z.id, z.current_temp, z.temp_min <= z.current_temp <= z.temp_max, "auto_sim"))

        zone_rows = {"A": (1, 2), "B": (1, 2, 3), "C": (1, 2)}
        for z in zones:
            for r in zone_rows[z.id]:
                for lvl in (1, 2):
                    for c in (1, 2):
                        bid = f"{z.id}{r}-T{lvl}-0{c}"
                        unconfigured = (bid == "C2-T2-02")
                        max_w = 0.0 if unconfigured else 2500.0
                        max_v = 0.0 if unconfigured else 12.0
                        temp_val = z.current_temp
                        if bid == "B2-T1-02":
                            temp_val = 4.9  # temp anomaly
                        status_val = "quarantine" if bid == "A2-T2-02" else "available"
                        q_reason = "Ô cách ly kiểm dịch (Không tính cân bằng tải)" if bid == "A2-T2-02" else ""
                        self.bins[bid] = BinLocation(
                            id=bid,
                            zone_id=z.id,
                            row_num=r,
                            level_num=lvl,
                            col_num=c,
                            door_distance=(r - 1) * 2 + c,
                            max_weight_kg=max_w,
                            max_volume_m3=max_v,
                            status=status_val,
                            adjacent_ids=[],
                            current_temp=temp_val,
                            quarantine_reason=q_reason,
                            qr_code=f"QR-BIN-{bid}",
                        )

        # Compute adjacency (left/right col, up/down level, opposite row)
        for bid, b in self.bins.items():
            adj = []
            for obid, ob in self.bins.items():
                if obid == bid or ob.zone_id != b.zone_id:
                    continue
                if ob.row_num == b.row_num and ob.level_num == b.level_num and abs(ob.col_num - b.col_num) == 1:
                    adj.append(obid)
                elif ob.row_num == b.row_num and ob.col_num == b.col_num and abs(ob.level_num - b.level_num) == 1:
                    adj.append(obid)
                elif ob.level_num == b.level_num and ob.col_num == b.col_num and abs(ob.row_num - b.row_num) == 1:
                    adj.append(obid)
            b.adjacent_ids = adj

        # 4. Seed Lots (D2) — Phân bổ đúng dãy tránh lây nhiễm chéo (ngày tháng tính động theo hiện tại)
        seed_lots = [
            # Khu A: Dãy A1 (thịt & hải sản sống đông), Dãy A2 (đông lạnh đóng gói + A2-T2-02 Cách ly)
            InventoryLot("L01", f"LOT-{ym}-01", "SKU-BO-01", "A1-T1-01", 1250, 6.2, 5, _d(-108), _d(24), "MeatMaster VN"),
            InventoryLot("L02", f"LOT-{ym}-02", "SKU-TOM-09", "A1-T1-01", 650, 3.0, 3, _d(-21), _d(3), "MinhPhu Seafood"),
            InventoryLot("L03", f"LOT-{ym}-03", "SKU-CA-10", "A1-T1-02", 1450, 6.6, 6, _d(-25), _d(50), "NordicFish"),
            InventoryLot("L04", f"LOT-{ym}-04", "SKU-BO-01", "A1-T2-01", 1100, 5.0, 4, _d(-42), _d(2), "MeatMaster VN"),
            InventoryLot("L05", f"LOT-{ym}-05", "SKU-HEO-02", "A2-T1-01", 1800, 8.4, 7, _d(-8), _d(55), "GlobalFood Co"),
            InventoryLot("L06", f"LOT-{ym}-06", "SKU-GA-03", "A2-T2-02", 400, 2.0, 2, _d(-8), _d(60), "AgriCold Ltd"),

            # Khu B: Dãy B1 (thịt tươi/sống), Dãy B2 (sữa & trứng), Dãy B3 (đồ ăn liền DELI)
            InventoryLot("L07", f"LOT-{ym}-07", "SKU-HEO-02", "B1-T1-01", 2280, 10.6, 9, _d(-6), _d(9), "GlobalFood Co"),
            InventoryLot("L08", f"LOT-{ym}-08", "SKU-GA-03", "B1-T1-02", 1550, 7.2, 6, _d(-7), _d(14), "AgriCold Ltd"),
            InventoryLot("L09", f"LOT-{ym}-09", "SKU-SUA-05", "B2-T1-01", 2150, 9.8, 8, _d(-14), _d(6), "Vinamilk Cold"),
            InventoryLot("L10", f"LOT-{ym}-10", "SKU-PHOMAI-06", "B2-T1-02", 850, 3.8, 3, _d(-16), _d(-2), "DairyCool"),
            InventoryLot("L11", f"LOT-{ym}-11", "SKU-CHIN-04", "B3-T1-01", 1850, 8.6, 7, _d(-16), _d(40), "CP Foods"),
            InventoryLot("L12", f"LOT-{ym}-12", "SKU-CHIN-04", "B3-T1-02", 1500, 6.8, 6, _d(-12), _d(47), "CP Foods"),

            # Khu C: Dãy C1, C2 (PRODUCE - Rau củ quả)
            InventoryLot("L13", f"LOT-{ym}-13", "SKU-RAU-07", "C1-T1-01", 1400, 7.4, 6, _d(-4), _d(3), "DalatFarm"),
            InventoryLot("L14", f"LOT-{ym}-14", "SKU-TAO-08", "C1-T1-02", 1100, 5.2, 4, _d(-16), _d(29), "FruitImport"),
            InventoryLot("L15", f"LOT-{ym}-15", "SKU-RAU-07", "C2-T1-01", 1650, 8.0, 6, _d(-3), _d(5), "DalatFarm"),
            InventoryLot("L16", f"LOT-{ym}-16", "SKU-MAM-11", "C2-T2-01", 550, 2.4, 2, _d(-134), _d(230), "VietSpice"),
        ]
        for lot in seed_lots:
            self.lots[lot.id] = lot

        self.run_expiry_scan(user=None)
        self._refresh_all_bin_statuses()

        # 5. Seed ASNs (D1) ready for Receiving / QC / Putaway demo
        seed_asns = [
            ASNRecord("ASN01", f"ASN-{ym}-101", "MeatMaster VN", "SKU-BO-01", 600.0, 2, 2.8, _d(86), -25.0, -18.0, f"LOT-{ym}-901", "pending_receive", created_at=_ts(-3, -10)),
            ASNRecord("ASN02", f"ASN-{ym}-102", "Vinamilk Cold", "SKU-SUA-05", 450.0, 2, 2.2, _d(10), 0.0, 4.0, f"LOT-{ym}-902", "matched_wait_qc", received_weight_kg=450.0, created_at=_ts(-2, -20)),
            ASNRecord("ASN03", f"ASN-{ym}-103", "NordicFish", "SKU-CA-10", 500.0, 2, 2.4, _d(104), -25.0, -18.0, f"LOT-{ym}-903", "qc_passed", received_weight_kg=500.0, qc_temp=-20.4, qc_result="Đạt", created_at=_ts(-1, -15)),
        ]
        for a in seed_asns:
            self.asns[a.id] = a

        # 6. Seed Outbound Orders (D3)
        seed_orders = [
            OutboundOrder("ORD01", f"SO-{ym}-01", "Siêu thị Co.opMart", "coop@example.vn", "SKU-BO-01", 400.0, status="pending", created_at=_ts(-2, 0)),
            OutboundOrder("ORD02", f"SO-{ym}-02", "Bách Hóa Xanh Q7", "bhx@example.vn", "SKU-BO-01", 300.0, status="pending", created_at=_ts(-1, -30)),
            OutboundOrder("ORD03", f"SO-{ym}-03", "Nhà hàng Hải Sản Biển Đông", "biendong@example.vn", "SKU-CA-10", 250.0, status="pending", created_at=_ts(0, -40)),
        ]
        for o in seed_orders:
            self.orders[o.id] = o

        # 7. Seed Cycle Count (D6)
        self.generate_abc_cycle_count(user=None, limit=4)

        # 8. Seed initial Audit Logs (D7)
        self.log_audit(seed_users[1], "MIS", "Khởi tạo hệ thống", "SYSTEM", "Khởi tạo dữ liệu mẫu FrostFlow WMS (D1-D8)")
        self.log_audit(seed_users[2], "Inbound", "Tiếp nhận ASN", "LOT-2611-901", "Nhận ASN-2611-101 từ MeatMaster VN")
        self.log_audit(seed_users[3], "Inbound", "Kiểm tra QC", "LOT-2611-903", "Đo nhiệt độ lõi -21.2°C -> Đạt QC")

    # -----------------------------------------------------------------------
    # Auth & Session Management (FR-MIS-04, FR-MIS-06, FR-MIS-17, NFR-MIS-04/08)
    # -----------------------------------------------------------------------
    def login(self, username: str, password: str) -> SessionInfo:
        user = next((u for u in self.users.values() if u.username == username), None)
        if not user or not verify_password(password, user.password_hash):
            raise ValueError("Sai tên đăng nhập hoặc mật khẩu.")
        if user.status == "locked":
            raise PermissionError("Tài khoản đã bị khóa. Vui lòng liên hệ Quản trị viên.")
        now = datetime.now()
        token = secrets.token_urlsafe(24)
        sess = SessionInfo(token=token, user_id=user.id, username=user.username, role=user.role, created_at=now, last_activity=now)
        self.sessions[token] = sess
        self.log_audit(user, "Auth", "Đăng nhập", user.id, f"Đăng nhập thành công với vai trò {ROLE_LABELS.get(user.role, user.role)}")
        return sess

    def get_session_user(self, token: Optional[str], touch: bool = True) -> Optional[UserAccount]:
        if not token or token not in self.sessions:
            return None
        sess = self.sessions[token]
        now = datetime.now()
        if (now - sess.last_activity) > timedelta(minutes=self.session_timeout_minutes):
            user = self.users.get(sess.user_id)
            del self.sessions[token]
            if user:
                self.log_audit(user, "Auth", "Hết phiên tự động", user.id, f"Tự động đăng xuất sau {self.session_timeout_minutes} phút không thao tác (NFR-MIS-04)")
            return None
        user = self.users.get(sess.user_id)
        if not user or user.status == "locked":
            self.sessions.pop(token, None)
            return None
        if touch:
            sess.last_activity = now
        return user

    def logout(self, token: str) -> None:
        sess = self.sessions.pop(token, None)
        if sess:
            user = self.users.get(sess.user_id)
            self.log_audit(user, "Auth", "Đăng xuất", sess.user_id, "Người dùng đăng xuất")

    def require_roles(self, user: Optional[UserAccount], allowed: Set[str]) -> UserAccount:
        if not user:
            raise PermissionError("Phiên đăng nhập đã hết hạn hoặc chưa đăng nhập.")
        if user.role not in allowed:
            raise PermissionError(f"Từ chối phân quyền: vai trò '{ROLE_LABELS.get(user.role, user.role)}' không có quyền thực hiện thao tác này.")
        return user

    # -----------------------------------------------------------------------
    # Bin & Heatmap Calculations (FR-MIS-01, FR-MIS-11, FR-IN-09, FR-IN-10)
    # -----------------------------------------------------------------------
    def _cleanup_expired_reservations(self) -> None:
        now = datetime.now()
        expired = [bid for bid, res in self.reservations.items() if res.expires_at <= now]
        for bid in expired:
            res = self.reservations.pop(bid)
            self.log_audit(None, "Inbound", "Tự nhả giữ chỗ", bid, f"Hết 20 phút giữ chỗ cho {res.lot_ref}")

    def _bin_active_lots(self, bin_id: str) -> List[InventoryLot]:
        return [
            lt for lt in self.lots.values()
            if lt.bin_id == bin_id and lt.status not in {"disposed", "inactive"} and lt.weight_kg > 0
        ]

    def get_bin_metrics(self, bin_id: str) -> Dict[str, Any]:
        self._cleanup_expired_reservations()
        b = self.bins[bin_id]
        lots = self._bin_active_lots(bin_id)
        used_w = round(sum(lt.weight_kg for lt in lots), 1)
        used_v = round(sum(lt.volume_m3 for lt in lots), 2)
        configured = b.max_weight_kg > 0 and b.max_volume_m3 > 0

        if not configured:
            weight_pct = 0.0
            vol_pct = 0.0
            fill_pct = 0.0
            heat_level = "unconfigured"
        else:
            weight_pct = round((used_w / b.max_weight_kg) * 100, 1)
            vol_pct = round((used_v / b.max_volume_m3) * 100, 1)
            fill_pct = round(max(weight_pct, vol_pct), 1)
            if b.status == "quarantine":
                heat_level = "quarantine"
            elif fill_pct >= 80:
                heat_level = "overload"
            elif fill_pct >= 60:
                heat_level = "optimal"
            elif fill_pct > 0:
                heat_level = "low"
            else:
                heat_level = "empty"

        zone = self.zones[b.zone_id]
        temp_ok = zone.temp_min <= b.current_temp <= zone.temp_max
        res = self.reservations.get(bin_id)
        food_groups = list({self.skus[lt.sku_code].food_group for lt in lots if lt.sku_code in self.skus})

        qr_content = (
            f"FrostFlow WMS | VI TRI O KE\n"
            f"Ma QR: {b.qr_code}\n"
            f"O ke: {b.id} | Khu {b.zone_id} ({zone.name})\n"
            f"Nhiet do: {b.current_temp:.1f}C | Tai trong: {used_w:.0f}/{b.max_weight_kg:.0f} kg ({fill_pct}%)\n"
            f"Lo dang luu: {', '.join(lt.lot_code for lt in lots) if lots else 'Trong'}"
        )
        qr_target = f"{self.public_base_url}/qr?type=bin&code={b.id}" if self.public_base_url else qr_content

        return {
            "id": b.id,
            "zone_id": b.zone_id,
            "row_num": b.row_num,
            "level_num": b.level_num,
            "col_num": b.col_num,
            "door_distance": b.door_distance,
            "max_weight_kg": b.max_weight_kg,
            "max_volume_m3": b.max_volume_m3,
            "used_weight_kg": used_w,
            "used_volume_m3": used_v,
            "weight_pct": weight_pct,
            "volume_pct": vol_pct,
            "fill_pct": fill_pct,
            "configured": configured,
            "heat_level": heat_level,
            "status": "reserved" if res else b.status,
            "reserved_by": res.username if res else "",
            "reserved_lot": res.lot_ref if res else "",
            "reserved_expires": res.expires_at.strftime("%H:%M:%S") if res else "",
            "current_temp": b.current_temp,
            "temp_ok": temp_ok,
            "adjacent_ids": b.adjacent_ids,
            "food_groups": food_groups,
            "qr_code": b.qr_code,
            "qr_url": f"{self.public_base_url}/qr?type=bin&code={b.id}" if self.public_base_url else "",
            "qr_content": qr_content,
            "qr_svg": generate_qr_svg(qr_target, 87),
            "quarantine_reason": b.quarantine_reason,
            "lots": [
                {
                    **asdict(lt),
                    "sku_name": self.skus[lt.sku_code].name if lt.sku_code in self.skus else lt.sku_code,
                    "food_group": self.skus[lt.sku_code].food_group if lt.sku_code in self.skus else "",
                    "days_to_expiry": self._days_to_expiry(lt.expiry_date),
                }
                for lt in sorted(lots, key=lambda x: x.expiry_date)
            ],
        }

    def _refresh_all_bin_statuses(self) -> None:
        for bid, b in self.bins.items():
            if b.status == "quarantine":
                continue
            lots = self._bin_active_lots(bid)
            if not lots:
                b.status = "available"
            elif b.max_weight_kg > 0 and b.max_volume_m3 > 0:
                used_w = sum(lt.weight_kg for lt in lots)
                used_v = sum(lt.volume_m3 for lt in lots)
                fill = max(used_w / b.max_weight_kg, used_v / b.max_volume_m3) * 100
                b.status = "full" if fill >= 95 else "occupied"

    def _days_to_expiry(self, expiry_date_str: str) -> int:
        return (date.fromisoformat(expiry_date_str) - date.today()).days

    def _days_in_storage(self, inbound_date_str: str) -> int:
        return max(0, (date.today() - date.fromisoformat(inbound_date_str)).days)

    # -----------------------------------------------------------------------
    # INBOUND MODULE (FR-IN-01 .. FR-IN-13)
    # -----------------------------------------------------------------------
    def create_asn(self, user: Optional[UserAccount], data: dict) -> dict:
        self.require_roles(user, {"admin", "manager", "receiver"})
        sku_code = data["sku_code"].strip()
        if sku_code not in self.skus or not self.skus[sku_code].active:
            raise ValueError(f"Mã SKU '{sku_code}' không tồn tại hoặc đã bị vô hiệu hóa.")
        weight = float(data["expected_weight_kg"])
        pallets = int(data["expected_pallets"])
        vol = float(data["pallet_volume_m3"])
        exp_date = data["expiry_date"]
        if weight <= 0 or pallets <= 0 or vol <= 0:
            raise ValueError("Khối lượng, số pallet và thể tích phải lớn hơn 0 (NFR-IN-04).")
        if date.fromisoformat(exp_date) < date.today():
            raise ValueError("Hạn sử dụng không được nhỏ hơn ngày hiện tại (NFR-IN-04).")

        sku = self.skus[sku_code]
        asn_id = f"ASN-{uuid.uuid4().hex[:5].upper()}"
        lot_code = f"LOT-2611-{uuid.uuid4().hex[:4].upper()}"
        asn = ASNRecord(
            id=asn_id,
            asn_code=data.get("asn_code") or f"ASN-2611-{uuid.uuid4().hex[:3].upper()}",
            supplier=data["supplier"].strip(),
            sku_code=sku_code,
            expected_weight_kg=weight,
            expected_pallets=pallets,
            pallet_volume_m3=vol,
            expiry_date=exp_date,
            req_temp_min=sku.temp_min,
            req_temp_max=sku.temp_max,
            lot_code=lot_code,
            status="pending_receive",
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        )
        self.asns[asn.id] = asn
        self.log_audit(user, "Inbound", "Tiếp nhận ASN & Sinh QR (FR-IN-01/02)", asn.lot_code, f"Tạo {asn.asn_code} từ {asn.supplier}, SKU {sku_code}, {weight}kg")
        qr_text = self._asn_qr_text(asn)
        qr_url = self._qr_url("lot", asn.lot_code)
        return {**asdict(asn), "qr_url": qr_url, "qr_content": qr_text, "qr_svg": generate_qr_svg(qr_url or qr_text, 96)}

    def _qr_url(self, kind: str, code: str) -> str:
        if not self.public_base_url:
            return ""
        return f"{self.public_base_url}/qr?type={kind}&code={code}"

    def _asn_qr_text(self, asn: ASNRecord) -> str:
        sku = self.skus.get(asn.sku_code)
        sku_name = sku.name if sku else asn.sku_code
        return (
            f"FrostFlow WMS | LO NHAP KHO\n"
            f"Ma lo: {asn.lot_code}\n"
            f"ASN: {asn.asn_code} | NCC: {asn.supplier}\n"
            f"SKU: {asn.sku_code} - {sku_name}\n"
            f"Khoi luong: {asn.expected_weight_kg:.0f} kg | HSD: {asn.expiry_date}\n"
            f"Trang thai: {asn.status}"
        )

    def _lot_qr_text(self, lt: Lot) -> str:
        sku = self.skus.get(lt.sku_code)
        sku_name = sku.name if sku else lt.sku_code
        return (
            f"FrostFlow WMS | LO TON KHO\n"
            f"Ma lo: {lt.lot_code}\n"
            f"SKU: {lt.sku_code} - {sku_name}\n"
            f"Vi tri: {lt.bin_id} | Khoi luong: {lt.weight_kg:.0f} kg\n"
            f"HSD: {lt.expiry_date} | Trang thai: {lt.status}"
        )

    def _tracking_qr_text(self, order: OutboundOrder) -> str:
        sku = self.skus.get(order.sku_code)
        sku_name = sku.name if sku else order.sku_code
        return (
            f"FrostFlow WMS | TEM VAN CHUYEN\n"
            f"Ma van don: {order.tracking_code}\n"
            f"Don xuat: {order.order_code} | Khach: {order.customer_name}\n"
            f"SKU: {order.sku_code} - {sku_name}\n"
            f"Khoi luong: {order.requested_weight_kg:.0f} kg | Trang thai: {order.status}"
        )

    def reprint_asn_qr(self, user: Optional[UserAccount], asn_id: str) -> dict:
        self.require_roles(user, {"admin", "manager", "receiver"})
        asn = self.asns.get(asn_id)
        if not asn:
            raise ValueError("Không tìm thấy ASN.")
        asn.qr_reprint_count += 1
        self.log_audit(user, "Inbound", "In lại tem QR (FR-IN-02)", asn.lot_code, f"Lần in lại #{asn.qr_reprint_count}")
        qr_text = self._asn_qr_text(asn)
        qr_url = self._qr_url("lot", asn.lot_code)
        return {"lot_code": asn.lot_code, "reprint_count": asn.qr_reprint_count, "qr_url": qr_url, "qr_content": qr_text, "qr_svg": generate_qr_svg(qr_url or qr_text, 112)}

    def match_asn_receiving(self, user: Optional[UserAccount], asn_id_or_lot: str, actual_weight: float, actual_sku: str, note: str = "") -> dict:
        self.require_roles(user, {"admin", "manager", "receiver"})
        ref = _extract_qr_identifier(asn_id_or_lot)
        asn = self.asns.get(ref) or next((a for a in self.asns.values() if a.lot_code == ref or a.asn_code == ref), None)
        if not asn:
            raise ValueError("Không tìm thấy mã lô/ASN trên hệ thống (FR-IN-03).")
        if actual_sku and actual_sku != asn.sku_code:
            asn.status = "rejected"
            asn.discrepancy_note = f"Sai mã hàng: nhận {actual_sku}, ASN yêu cầu {asn.sku_code}"
            self.log_audit(user, "Inbound", "Từ chối sai mã hàng (FR-IN-04)", asn.lot_code, asn.discrepancy_note)
            raise ValueError(f"CẢNH BÁO ĐỎ: Sai mã hàng ({actual_sku} ≠ {asn.sku_code})! Từ chối tiếp nhận.")
        if actual_weight <= 0:
            raise ValueError("Số lượng thực nhận phải > 0.")
        asn.received_weight_kg = actual_weight
        if abs(actual_weight - asn.expected_weight_kg) > 0.01:
            asn.status = "discrepancy_wait_qc"
            asn.discrepancy_note = note or f"Chênh lệch SL: thực nhận {actual_weight}kg / ASN {asn.expected_weight_kg}kg"
        else:
            asn.status = "matched_wait_qc"
            asn.discrepancy_note = "Khớp 100% ASN"
        self.log_audit(user, "Inbound", "Đối chiếu thực nhận ASN (FR-IN-04)", asn.lot_code, asn.discrepancy_note)
        return asdict(asn)

    def perform_qc(
        self,
        user: Optional[UserAccount],
        asn_id: str,
        core_temp: float,
        packaging_ok: bool,
        defect_type: str = "",
        defect_scope: str = "toan_phan",
        defect_weight_kg: float = 0.0,
        defect_note: str = "",
    ) -> dict:
        # NFR-IN-05: Only QC (or Admin/Manager for demo) can record QC
        self.require_roles(user, {"admin", "qc"})
        asn = self.asns.get(asn_id)
        if not asn:
            raise ValueError("Không tìm thấy ASN.")
        if asn.status not in {"matched_wait_qc", "discrepancy_wait_qc"}:
            raise ValueError("Chỉ được kiểm tra QC sau khi đã đối chiếu thực nhận (FR-IN-04).")
        if core_temp < -50 or core_temp > 50:
            raise ValueError("Nhiệt độ lõi nằm ngoài khoảng đo hợp lý (-50°C ~ 50°C) (NFR-IN-04).")
        asn.qc_temp = core_temp
        temp_ok = asn.req_temp_min <= core_temp <= asn.req_temp_max

        if temp_ok and packaging_ok:
            asn.qc_result = "Đạt"
            asn.status = "qc_passed"
            self.log_audit(user, "Inbound", "Kiểm tra QC Đạt (FR-IN-05/06)", asn.lot_code, f"Nhiệt độ lõi {core_temp}°C (Chuẩn {asn.req_temp_min}~{asn.req_temp_max}°C), bao bì đạt")
            return {"status": "qc_passed", "asn": asdict(asn)}

        # Failed QC -> FR-IN-07 & FR-IN-08
        asn.qc_result = "Không đạt"
        asn.defect_type = defect_type or ("Vượt ngưỡng nhiệt độ" if not temp_ok else "Hư hỏng bao bì")
        asn.defect_scope = defect_scope
        total_rec = asn.received_weight_kg or asn.expected_weight_kg
        if defect_scope == "cuc_bo" and 0 < defect_weight_kg < total_rec:
            asn.defect_weight_kg = defect_weight_kg
            asn.received_weight_kg = round(total_rec - defect_weight_kg, 1)
            asn.status = "qc_passed"  # passing portion continues to Putaway
            asn.defect_note = f"{defect_note} (Tách {defect_weight_kg}kg lỗi cách ly, giữ {asn.received_weight_kg}kg đạt)"
            self.log_audit(user, "Inbound", "QC Lỗi cục bộ & Tách lô (FR-IN-07)", asn.lot_code, asn.defect_note)
            return {"status": "partial_passed", "asn": asdict(asn)}
        else:
            asn.defect_weight_kg = total_rec
            asn.defect_note = defect_note or f"Toàn phần không đạt: {asn.defect_type}"
            asn.status = "quarantined"
            self.log_audit(user, "Inbound", "Cách ly lô không đạt QC (FR-IN-08)", asn.lot_code, f"Nhiệt {core_temp}°C — {asn.defect_note}")
            return {"status": "quarantined", "asn": asdict(asn)}

    def decide_quarantine_asn(self, user: Optional[UserAccount], asn_id: str, decision: str) -> dict:
        # NFR-IN-05: Only Manager (or Admin) approves exceptions
        self.require_roles(user, {"admin", "manager"})
        asn = self.asns.get(asn_id)
        if not asn:
            raise ValueError("Không tìm thấy ASN.")
        asn.exception_decision = decision
        if decision == "tai_kiem":
            asn.status = "matched_wait_qc"
        elif decision == "tra_ncc":
            asn.status = "rejected"
        elif decision == "tieu_huy":
            asn.status = "rejected"
        self.log_audit(user, "Inbound", f"Quyết định ngoại lệ QC: {decision} (FR-IN-08)", asn.lot_code, f"Quản lý chọn phương án {decision}")
        return asdict(asn)

    def _has_cross_contamination(self, bin_obj: BinLocation, sku: SKU) -> Tuple[bool, str]:
        conflict_groups = self.incompatibility_matrix.get(sku.food_group, set())
        # Check same bin AND adjacent bins
        check_bins = [bin_obj.id] + bin_obj.adjacent_ids
        for check_id in check_bins:
            if check_id not in self.bins:
                continue
            for lt in self._bin_active_lots(check_id):
                other_sku = self.skus.get(lt.sku_code)
                if other_sku and other_sku.food_group in conflict_groups:
                    return True, f"Xung đột lây nhiễm chéo với {self.food_groups.get(other_sku.food_group)} tại {check_id}"
        return False, ""

    def filter_valid_bins(self, sku_code: str, weight_kg: float, volume_m3: float, target_zone_id: Optional[str] = None) -> Dict[str, Any]:
        """FR-IN-09 & NFR-IN-06: Strict 100% filter (temp zone, capacity, cross-contamination, quarantine/reserved)."""
        self._cleanup_expired_reservations()
        sku = self.skus[sku_code]
        valid: List[Dict[str, Any]] = []
        rejected_reasons: List[str] = []

        for bid, b in self.bins.items():
            if target_zone_id and b.zone_id != target_zone_id:
                continue
            z = self.zones[b.zone_id]
            if b.status == "quarantine":
                rejected_reasons.append(f"{bid}: Đang cách ly")
                continue
            if bid in self.reservations:
                rejected_reasons.append(f"{bid}: Đang giữ chỗ bởi {self.reservations[bid].username}")
                continue
            if b.max_weight_kg <= 0 or b.max_volume_m3 <= 0:
                rejected_reasons.append(f"{bid}: Chưa khai báo sức chứa")
                continue
            # Check temp zone compatibility: zone range overlaps/fits SKU range
            if not (z.temp_min >= sku.temp_min - 2.5 and z.temp_max <= sku.temp_max + 2.5):
                continue

            m = self.get_bin_metrics(bid)
            if m["used_weight_kg"] + weight_kg > b.max_weight_kg:
                rejected_reasons.append(f"{bid}: Vượt tải trọng ({m['used_weight_kg']}+{weight_kg} > {b.max_weight_kg}kg)")
                continue
            if m["used_volume_m3"] + volume_m3 > b.max_volume_m3:
                rejected_reasons.append(f"{bid}: Không đủ thể tích")
                continue

            conflict, msg = self._has_cross_contamination(b, sku)
            if conflict:
                rejected_reasons.append(f"{bid}: {msg}")
                continue

            valid.append(m)

        return {"valid_bins": valid, "rejected_sample": rejected_reasons[:6]}

    def suggest_and_reserve_putaway(
        self,
        user: Optional[UserAccount],
        asn_id: str,
        reserve_top1: bool = True,
        target_zone_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """FR-IN-09, FR-IN-10, FR-IN-11, FR-IN-13, NFR-IN-01/03/06."""
        self.require_roles(user, {"admin", "manager", "putaway"})
        asn = self.asns.get(asn_id)
        if not asn:
            raise ValueError("Không tìm thấy ASN.")
        if asn.status != "qc_passed":
            raise ValueError("Lô hàng chưa Đạt QC hoặc đang bị Cách ly, không thể gợi ý cất hàng (FR-IN-09).")

        weight_kg = asn.received_weight_kg or asn.expected_weight_kg
        volume_m3 = asn.pallet_volume_m3
        sku = self.skus[asn.sku_code]
        days_left = self._days_to_expiry(asn.expiry_date)

        with self._global_lock:
            flt = self.filter_valid_bins(asn.sku_code, weight_kg, volume_m3, target_zone_id=target_zone_id)
            valid_bins = flt["valid_bins"]
            if not valid_bins:
                self.log_audit(user, "Inbound", "Cảnh báo hết chỗ Putaway (FR-IN-13)", asn.lot_code, "Không còn vị trí hợp lệ sau lọc FR-IN-09")
                return {"status": "no_space", "suggestions": [], "rejected_sample": flt["rejected_sample"], "alert_fr_in_13": True}

            w = self.putaway_weights
            if sum(w.values()) != 100:
                w = {"balance": 40, "door": 25, "level_weight": 20, "same_group": 15}

            scored: List[Tuple[float, Dict[str, Any]]] = []
            for m in valid_bins:
                new_w_pct = ((m["used_weight_kg"] + weight_kg) / m["max_weight_kg"]) * 100
                new_v_pct = ((m["used_volume_m3"] + volume_m3) / m["max_volume_m3"]) * 100
                proj_fill = max(new_w_pct, new_v_pct)

                # (1) Load balance: lower projected fill => higher score (0..100)
                score_balance = max(0.0, 100.0 - proj_fill)

                # (2) Near door for near-expiry / high outbound frequency SKUs
                urgent = (days_left <= sku.near_expiry_days) or (sku.outbound_freq >= 30)
                if urgent:
                    score_door = max(20.0, 100.0 - (m["door_distance"] - 1) * 25.0)
                else:
                    score_door = 60.0

                # (3) Heavy items on Level 1 (low), light items on Level 2 (high)
                is_heavy = weight_kg >= 700.0
                if (is_heavy and m["level_num"] == 1) or ((not is_heavy) and m["level_num"] == 2):
                    score_level = 100.0
                else:
                    score_level = 45.0

                # (4) Same food group clustered nearby
                same_group = sku.food_group in m["food_groups"]
                if not same_group:
                    for adj_id in m["adjacent_ids"]:
                        if adj_id in self.bins:
                            for lt in self._bin_active_lots(adj_id):
                                if self.skus.get(lt.sku_code) and self.skus[lt.sku_code].food_group == sku.food_group:
                                    same_group = True
                                    break
                score_group = 100.0 if same_group else 50.0

                total_score = round(
                    (w["balance"] * score_balance
                     + w["door"] * score_door
                     + w["level_weight"] * score_level
                     + w["same_group"] * score_group) / 100.0,
                    1,
                )

                scored.append((
                    total_score,
                    {
                        "bin_id": m["id"],
                        "zone_id": m["zone_id"],
                        "zone_name": self.zones[m["zone_id"]].name,
                        "row_num": m["row_num"],
                        "level_num": m["level_num"],
                        "current_fill_pct": m["fill_pct"],
                        "projected_fill_pct": round(proj_fill, 1),
                        "current_temp": m["current_temp"],
                        "total_score": total_score,
                        "breakdown": {
                            "balance": round(score_balance, 1),
                            "door": round(score_door, 1),
                            "level_weight": round(score_level, 1),
                            "same_group": round(score_group, 1),
                        },
                        "qr_code": m["qr_code"],
                    },
                ))

            scored.sort(key=lambda x: (x[0], -x[1]["projected_fill_pct"]), reverse=True)
            top_list = [s[1] for s in scored[:4]]

            # FR-IN-11: Real-time 20-minute reservation on top-1 slot
            reserved = None
            if reserve_top1 and top_list:
                # Release any prior reservation held for this lot
                for rbid in [k for k, v in self.reservations.items() if v.lot_ref == asn.id]:
                    del self.reservations[rbid]
                top_bin = top_list[0]["bin_id"]
                now = datetime.now()
                res_obj = Reservation(
                    bin_id=top_bin,
                    lot_ref=asn.id,
                    user_id=user.id,
                    username=user.username,
                    reserved_at=now,
                    expires_at=now + timedelta(minutes=20),
                )
                self.reservations[top_bin] = res_obj
                reserved = {
                    "bin_id": top_bin,
                    "expires_at": res_obj.expires_at.strftime("%H:%M:%S"),
                }
                self.log_audit(user, "Inbound", "Xếp hạng & Giữ chỗ 20p (FR-IN-10/11)", asn.lot_code, f"Giữ chỗ ô {top_bin} (Điểm {top_list[0]['total_score']})")

            zone_near_full = any(
                self.get_zone_fill_pct(s["zone_id"]) >= 80.0 for s in top_list[:1]
            )
            return {
                "status": "ok",
                "suggestions": top_list,
                "reserved": reserved,
                "zone_near_full_warning": zone_near_full,
                "rejected_sample": flt["rejected_sample"],
            }

    def release_reservation(self, user: Optional[UserAccount], bin_id: str) -> None:
        self.require_roles(user, {"admin", "manager", "putaway"})
        res = self.reservations.pop(bin_id, None)
        if res:
            self.log_audit(user, "Inbound", "Hủy giữ chỗ (FR-IN-11)", bin_id, f"Nhả giữ chỗ cho lô {res.lot_ref}")

    def confirm_putaway_scan(self, user: Optional[UserAccount], asn_id: str, scanned_bin_code: str) -> dict:
        """FR-IN-12 & FR-INV-04: Scan bin QR to confirm putaway, block wrong bin or wrong temp zone."""
        self.require_roles(user, {"admin", "manager", "putaway"})
        self._cleanup_expired_reservations()
        asn = self.asns.get(asn_id)
        if not asn or asn.status != "qc_passed":
            raise ValueError("Lô hàng không hợp lệ để cất hàng.")

        clean_bin_id = _extract_qr_identifier(scanned_bin_code).replace("QR-BIN-", "").strip().upper()
        if clean_bin_id not in self.bins:
            raise ValueError(f"Mã vị trí '{scanned_bin_code}' không tồn tại. Vui lòng quét lại.")

        b = self.bins[clean_bin_id]
        z = self.zones[b.zone_id]
        sku = self.skus[asn.sku_code]

        # Check temp zone first (FR-IN-12)
        if not (z.temp_min >= sku.temp_min - 2.5 and z.temp_max <= sku.temp_max + 2.5):
            self.log_audit(user, "Inbound", "Chặn cất sai vùng nhiệt (FR-IN-12)", clean_bin_id, f"Lô {asn.lot_code} yêu cầu {sku.temp_min}~{sku.temp_max}°C nhưng khu {z.id} là {z.temp_min}~{z.temp_max}°C")
            raise ValueError(f"CHẶN THAO TÁC (FR-IN-12): Sai vùng nhiệt độ! {clean_bin_id} thuộc {z.name} ({z.temp_min}~{z.temp_max}°C), hàng yêu cầu {sku.temp_min}~{sku.temp_max}°C.")

        # Re-check full FR-IN-09 / FR-IN-12 constraints at confirmation time
        if b.status == "quarantine":
            raise ValueError(f"CHẶN THAO TÁC (FR-INV-08): Ô {clean_bin_id} đang ở trạng thái Cách ly.")
        if b.max_weight_kg <= 0 or b.max_volume_m3 <= 0:
            raise ValueError(f"Ô {clean_bin_id} chưa cấu hình định mức sức chứa.")

        # Check reservation validity & ownership (FR-IN-11/12)
        res = next((r for r in self.reservations.values() if r.lot_ref == asn.id), None)
        if not res:
            raise ValueError("Giữ chỗ vị trí đã hết hạn hoặc chưa được tạo. Vui lòng gợi ý lại vị trí Putaway (FR-IN-11).")
        if res.bin_id != clean_bin_id:
            raise ValueError(f"Sai vị trí gợi ý! Hệ thống đã giữ chỗ ô {res.bin_id}, bạn vừa quét {clean_bin_id}. Vui lòng quét đúng ô {res.bin_id} hoặc hủy để gợi ý lại.")

        weight_kg = asn.received_weight_kg or asn.expected_weight_kg
        vol_m3 = asn.pallet_volume_m3
        active_lots = self._bin_active_lots(clean_bin_id)
        used_w = sum(lt.weight_kg for lt in active_lots)
        used_v = sum(lt.volume_m3 for lt in active_lots)
        if used_w + weight_kg > b.max_weight_kg + 1e-6 or used_v + vol_m3 > b.max_volume_m3 + 1e-6:
            raise ValueError(f"Ô {clean_bin_id} không còn đủ tải trọng hoặc thể tích tại thời điểm xác nhận.")

        incompat = self.incompatibility_matrix.get(sku.food_group, set())
        for adj_id in [clean_bin_id, *b.adjacent_ids]:
            for other_lt in self._bin_active_lots(adj_id):
                other_sku = self.skus.get(other_lt.sku_code)
                if other_sku and other_sku.food_group in incompat:
                    raise ValueError(f"Xung đột lây nhiễm chéo với nhóm {other_sku.food_group} tại ô {adj_id}.")

        # Apply FR-INV-04
        lot_id = f"L-{uuid.uuid4().hex[:5].upper()}"
        new_lot = InventoryLot(
            id=lot_id,
            lot_code=asn.lot_code,
            sku_code=asn.sku_code,
            bin_id=clean_bin_id,
            weight_kg=weight_kg,
            volume_m3=asn.pallet_volume_m3,
            pallets=asn.expected_pallets,
            inbound_date=date.today().isoformat(),
            expiry_date=asn.expiry_date,
            supplier=asn.supplier,
        )
        self.apply_inventory_change(user, "INBOUND", new_lot, weight_kg, f"Cất hàng vào ô {clean_bin_id} theo gợi ý Putaway")
        asn.status = "putaway_done"
        if res:
            self.reservations.pop(res.bin_id, None)
        return {"status": "ok", "lot": asdict(new_lot)}

    def handle_putaway_exception(self, user: Optional[UserAccount], asn_id: str, decision: str, target_zone_id: Optional[str] = None) -> dict:
        """FR-IN-13: Manager handles no-space / >=80% near-full exception."""
        self.require_roles(user, {"admin", "manager"})
        asn = self.asns.get(asn_id)
        if not asn:
            raise ValueError("Không tìm thấy ASN.")
        asn.exception_decision = decision
        if decision == "tu_choi":
            asn.status = "rejected"
            self.log_audit(user, "Inbound", "Quản lý từ chối nhận do hết chỗ (FR-IN-13)", asn.lot_code, "Từ chối nhập kho")
            return {"status": "rejected"}
        if decision == "cho":
            self.log_audit(user, "Inbound", "Giữ lô ở khu chờ (FR-IN-13)", asn.lot_code, "Chờ giải phóng vị trí")
            return {"status": "waiting"}
        if decision == "chuyen_khu":
            res = self.suggest_and_reserve_putaway(user, asn_id, reserve_top1=True, target_zone_id=target_zone_id)
            self.log_audit(user, "Inbound", "Chuyển khu cùng vùng nhiệt (FR-IN-13)", asn.lot_code, f"Chạy lại gợi ý cho khu {target_zone_id}")
            return res
        raise ValueError("Phương án ngoại lệ không hợp lệ.")

    # -----------------------------------------------------------------------
    # INVENTORY MODULE (FR-INV-01 .. FR-INV-14)
    # -----------------------------------------------------------------------
    def apply_inventory_change(
        self,
        user: Optional[UserAccount],
        tx_type: str,  # INBOUND | OUTBOUND | ADJUST
        lot: InventoryLot,
        delta_kg: float,
        note: str = "",
    ) -> None:
        """FR-INV-04 & NFR-INV-02: Single atomic inventory mutation gateway with Row-level Lock."""
        lock = self._get_row_lock(f"LOT:{lot.id}")
        acquired = lock.acquire(timeout=2.0)
        if not acquired:
            raise RuntimeError("Bản ghi tồn kho đang được xử lý bởi giao dịch khác (Timeout 2s). Vui lòng thử lại.")
        try:
            if tx_type == "INBOUND":
                self.lots[lot.id] = lot
            elif tx_type == "OUTBOUND":
                if lot.id not in self.lots:
                    raise ValueError("Lô hàng không tồn tại.")
                cur = self.lots[lot.id]
                if delta_kg > cur.weight_kg + 0.01:
                    raise ValueError(f"Không đủ tồn kho khả dụng tại {cur.lot_code} (hiện còn {cur.weight_kg}kg).")
                ratio = min(1.0, delta_kg / cur.weight_kg) if cur.weight_kg > 0 else 1.0
                cur.weight_kg = round(max(0.0, cur.weight_kg - delta_kg), 1)
                cur.volume_m3 = round(max(0.0, cur.volume_m3 * (1.0 - ratio)), 2)
                cur.pallets = max(0, round(cur.pallets * (1.0 - ratio)))
                if cur.weight_kg <= 0.1:
                    cur.status = "inactive"
            elif tx_type == "ADJUST":
                cur = self.lots[lot.id]
                if delta_kg < 0:
                    raise ValueError("Số lượng tồn sau điều chỉnh không thể âm.")
                cur.weight_kg = round(delta_kg, 1)
                if cur.weight_kg <= 0.1:
                    cur.status = "inactive"

            self.run_expiry_scan(user=None, log_it=False)
            self._refresh_all_bin_statuses()
            self.log_audit(user, "Inventory", f"Biến động tồn [{tx_type}] (FR-INV-04)", lot.lot_code, f"{note} | Tồn mới: {lot.weight_kg}kg tại {lot.bin_id}")
        finally:
            lock.release()

    def upsert_sku(self, user: Optional[UserAccount], data: dict) -> dict:
        """FR-INV-01, FR-INV-02, FR-MIS-03."""
        self.require_roles(user, {"admin", "manager"})
        code = data["sku_code"].strip().upper()
        t_min = float(data["temp_min"])
        t_max = float(data["temp_max"])
        shelf = int(data["shelf_life_days"])
        near_exp = int(data.get("near_expiry_days", 7))
        safety = float(data.get("safety_stock_kg", 500))
        if t_min >= t_max:
            raise ValueError("Nhiệt độ tối thiểu phải nhỏ hơn nhiệt độ tối đa.")
        if shelf <= 0 or near_exp <= 0 or near_exp > shelf:
            raise ValueError("Shelf life và ngưỡng cận date phải > 0 và ngưỡng cận date ≤ shelf life.")
        if safety <= 0:
            raise ValueError("Ngưỡng Safety Stock phải > 0 (FR-INV-02).")

        sku = SKU(
            sku_code=code,
            name=data["name"].strip(),
            unit=data.get("unit", "kg"),
            food_group=data["food_group"],
            temp_min=t_min,
            temp_max=t_max,
            shelf_life_days=shelf,
            near_expiry_days=near_exp,
            safety_stock_kg=safety,
            abc_class=data.get("abc_class", "B"),
            outbound_freq=int(data.get("outbound_freq", 15)),
            active=bool(data.get("active", True)),
        )
        self.skus[code] = sku
        # Update incompatibility matrix if provided (FR-MIS-03)
        if "incompatible_groups" in data and isinstance(data["incompatible_groups"], list):
            self.incompatibility_matrix[sku.food_group] = set(data["incompatible_groups"])
        self.log_audit(user, "MasterData", "Lưu SKU & Thuộc tính (FR-INV-01/02/FR-MIS-03)", code, f"{sku.name} | Nhóm {sku.food_group} | Safety {safety}kg")
        return asdict(sku)

    def toggle_sku_active(self, user: Optional[UserAccount], sku_code: str) -> dict:
        """FR-INV-01: Soft disable instead of physical delete."""
        self.require_roles(user, {"admin", "manager"})
        sku = self.skus.get(sku_code)
        if not sku:
            raise ValueError("Không tìm thấy SKU.")
        sku.active = not sku.active
        state = "Active" if sku.active else "Inactive (Vô hiệu hóa)"
        self.log_audit(user, "MasterData", "Đổi trạng thái SKU (FR-INV-01)", sku_code, f"Chuyển sang {state}")
        return asdict(sku)

    def run_expiry_scan(self, user: Optional[UserAccount], log_it: bool = True) -> dict:
        """FR-INV-03: Scan all active lots and classify Normal / Near Expiry / Expired."""
        changed = 0
        for lt in self.lots.values():
            if lt.status in {"quarantined", "disposed", "inactive"}:
                continue
            days = self._days_to_expiry(lt.expiry_date)
            near_thresh = self.skus[lt.sku_code].near_expiry_days if lt.sku_code in self.skus else 7
            new_st = "expired" if days <= 0 else ("near_expiry" if days <= near_thresh else "normal")
            if lt.status != new_st:
                lt.status = new_st
                changed += 1
        if log_it:
            self.log_audit(user, "Inventory", "Quét hạn sử dụng (FR-INV-03)", "ALL_LOTS", f"Đã quét {len(self.lots)} lô, cập nhật {changed} lô")
        return {"scanned": len(self.lots), "changed": changed}

    def quarantine_bin(self, user: Optional[UserAccount], bin_id: str, reason: str) -> dict:
        """FR-INV-08: Lock bin & lots inside as Quarantine."""
        self.require_roles(user, {"admin", "manager"})
        b = self.bins.get(bin_id)
        if not b:
            raise ValueError("Không tìm thấy ô kệ.")
        if b.status == "quarantine":
            raise ValueError(f"Ô {bin_id} đã ở trạng thái Cách ly từ trước.")
        b.status = "quarantine"
        b.quarantine_reason = reason or "Sự cố nhiệt độ / chất lượng"
        for lt in self._bin_active_lots(bin_id):
            lt.status = "quarantined"
        self.log_audit(user, "Inventory", "Khóa cách ly vị trí (FR-INV-08)", bin_id, f"Lý do: {b.quarantine_reason}")
        return self.get_bin_metrics(bin_id)

    def unquarantine_bin(self, user: Optional[UserAccount], bin_id: str) -> dict:
        self.require_roles(user, {"admin", "manager"})
        b = self.bins.get(bin_id)
        if not b:
            raise ValueError("Không tìm thấy ô kệ.")
        b.status = "available"
        b.quarantine_reason = ""
        for lt in self._bin_active_lots(bin_id):
            if lt.status == "quarantined":
                lt.status = "normal"
        self.run_expiry_scan(user=None, log_it=False)
        self._refresh_all_bin_statuses()
        self.log_audit(user, "Inventory", "Mở khóa vị trí cách ly", bin_id, "Khôi phục trạng thái hoạt động")
        return self.get_bin_metrics(bin_id)

    def create_internal_transfer(self, user: Optional[UserAccount], lot_id: str, to_bin_id: str, execute_now: bool = False) -> dict:
        """FR-INV-09: Manager creates transfer; target bin must pass FR-IN-09."""
        self.require_roles(user, {"admin", "manager", "putaway"})
        lot = self.lots.get(lot_id)
        if not lot or lot.weight_kg <= 0:
            raise ValueError("Không tìm thấy lô hàng hợp lệ.")
        flt = self.filter_valid_bins(lot.sku_code, lot.weight_kg, lot.volume_m3)
        valid_ids = {m["id"] for m in flt["valid_bins"]}
        if to_bin_id not in valid_ids:
            raise ValueError(f"Kệ đích {to_bin_id} không đạt bộ lọc hợp lệ FR-IN-09 (vùng nhiệt, sức chứa, lây nhiễm chéo hoặc đang cách ly).")

        order = TransferOrder(
            id=f"TRF-{uuid.uuid4().hex[:5].upper()}",
            lot_id=lot.id,
            lot_code=lot.lot_code,
            sku_name=self.skus[lot.sku_code].name,
            from_bin=lot.bin_id,
            to_bin=to_bin_id,
            weight_kg=lot.weight_kg,
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        )
        self.transfers[order.id] = order
        self.log_audit(user, "Inventory", "Tạo lệnh luân chuyển (FR-INV-09)", order.id, f"{lot.lot_code}: {lot.bin_id} -> {to_bin_id}")
        if execute_now:
            return self.complete_internal_transfer(user, order.id, lot.bin_id, to_bin_id)
        return asdict(order)

    def complete_internal_transfer(self, user: Optional[UserAccount], transfer_id: str, scan_from: str, scan_to: str) -> dict:
        self.require_roles(user, {"admin", "manager", "putaway"})
        trf = self.transfers.get(transfer_id)
        if not trf or trf.status == "completed":
            raise ValueError("Lệnh luân chuyển không tồn tại hoặc đã hoàn tất.")
        if scan_from.replace("QR-BIN-", "").strip().upper() != trf.from_bin:
            raise ValueError(f"Quét sai kệ nguồn! Cần quét {trf.from_bin}.")
        if scan_to.replace("QR-BIN-", "").strip().upper() != trf.to_bin:
            raise ValueError(f"Quét sai kệ đích! Cần quét {trf.to_bin}.")

        lot = self.lots.get(trf.lot_id)
        if not lot:
            raise ValueError("Lô hàng không còn tồn tại.")
        old_bin = lot.bin_id
        lot.bin_id = trf.to_bin
        if lot.status == "quarantined" and self.bins[trf.to_bin].status != "quarantine":
            lot.status = "normal"
            self.run_expiry_scan(user=None, log_it=False)
        trf.status = "completed"
        self._refresh_all_bin_statuses()
        self.log_audit(user, "Inventory", "Hoàn tất luân chuyển nội bộ (FR-INV-09)", lot.lot_code, f"Di chuyển {old_bin} -> {trf.to_bin} ({lot.weight_kg}kg)")
        return asdict(trf)

    def generate_abc_cycle_count(self, user: Optional[UserAccount], limit: int = 5) -> List[dict]:
        """FR-INV-05: Extract cycle count tasks prioritizing ABC classes."""
        abc_rank = {"A": 0, "B": 1, "C": 2}
        existing_lots = {t.lot_id for t in self.cycle_counts.values() if t.status in {"pending", "pending_approval"}}
        candidates = [
            lt for lt in self.lots.values()
            if lt.status not in {"disposed", "inactive"} and lt.weight_kg > 0 and lt.id not in existing_lots
        ]
        candidates.sort(key=lambda lt: abc_rank.get(self.skus[lt.sku_code].abc_class if lt.sku_code in self.skus else "C", 2))
        created = []
        for lt in candidates[:limit]:
            abc = self.skus[lt.sku_code].abc_class if lt.sku_code in self.skus else "B"
            t = CycleCountTask(
                id=f"CC-{uuid.uuid4().hex[:5].upper()}",
                bin_id=lt.bin_id,
                sku_code=lt.sku_code,
                lot_id=lt.id,
                lot_code=lt.lot_code,
                abc_class=abc,
                system_weight_kg=lt.weight_kg,
                created_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
            )
            self.cycle_counts[t.id] = t
            created.append(asdict(t))
        if user:
            self.log_audit(user, "Inventory", "Tạo danh sách kiểm kê ABC (FR-INV-05)", "CYCLE_COUNT", f"Sinh {len(created)} nhiệm vụ kiểm đếm")
        return created

    def submit_cycle_count(self, user: Optional[UserAccount], task_id: str, scanned_bin: str, actual_weight: float, reason: str = "") -> dict:
        """FR-INV-10: Blind count submission; creates approval ticket on discrepancy."""
        self.require_roles(user, {"admin", "manager", "auditor"})
        t = self.cycle_counts.get(task_id)
        if not t:
            raise ValueError("Không tìm thấy nhiệm vụ kiểm kê.")
        if scanned_bin.replace("QR-BIN-", "").strip().upper() != t.bin_id:
            raise ValueError(f"Vị trí quét không khớp nhiệm vụ ({t.bin_id}).")
        if actual_weight < 0:
            raise ValueError("Số lượng thực tế không thể âm.")

        t.actual_weight_kg = actual_weight
        t.diff_kg = round(actual_weight - t.system_weight_kg, 1)
        t.diff_pct = round((abs(t.diff_kg) / t.system_weight_kg) * 100, 1) if t.system_weight_kg > 0 else 0.0
        t.reason = reason

        if abs(t.diff_kg) < 0.01:
            t.status = "matched"
            if t.lot_id in self.lots:
                self.lots[t.lot_id].last_counted_at = datetime.now().strftime("%Y-%m-%d %H:%M")
            self.log_audit(user, "Inventory", "Kiểm kê khớp 100% (FR-INV-10)", t.lot_code, f"Tại {t.bin_id}: {actual_weight}kg")
        else:
            if t.diff_pct > 10 and not reason.strip():
                raise ValueError(f"Chênh lệch {t.diff_pct}% (>10%)! Bắt buộc nhập lý do nghi vấn (FR-INV-10).")
            t.status = "pending_approval"
            self.log_audit(user, "Inventory", "Sinh phiếu chênh lệch kiểm kê (FR-INV-10)", t.lot_code, f"Thực tế {actual_weight}kg vs Hệ thống {t.system_weight_kg}kg (Lệch {t.diff_kg}kg)")
        return asdict(t)

    def approve_cycle_count(self, user: Optional[UserAccount], task_id: str, approve: bool) -> dict:
        self.require_roles(user, {"admin", "manager"})
        t = self.cycle_counts.get(task_id)
        if not t or t.status != "pending_approval":
            raise ValueError("Phiếu kiểm kê không ở trạng thái chờ duyệt.")
        if approve:
            lot = self.lots.get(t.lot_id)
            if lot and t.actual_weight_kg is not None:
                self.apply_inventory_change(user, "ADJUST", lot, t.actual_weight_kg, f"Duyệt điều chỉnh kiểm kê {t.id}")
            t.status = "approved"
        else:
            t.status = "rejected"
            self.log_audit(user, "Inventory", "Từ chối điều chỉnh kiểm kê (FR-INV-10)", t.id, "Giữ nguyên sổ cũ, yêu cầu tái kiểm kê")
        return asdict(t)

    def create_disposal(self, user: Optional[UserAccount], lot_id: str, reason: str, witnesses: str) -> dict:
        """FR-INV-14: Create disposal request for expired or quarantined lots."""
        self.require_roles(user, {"admin", "manager"})
        lot = self.lots.get(lot_id)
        if not lot or lot.status not in {"expired", "quarantined"}:
            raise ValueError("Chỉ được lập phiếu hủy cho lô ở trạng thái 'Hết hạn' hoặc 'Cách ly' (FR-INV-14).")
        req = DisposalRequest(
            id=f"DSP-{uuid.uuid4().hex[:5].upper()}",
            lot_id=lot.id,
            lot_code=lot.lot_code,
            sku_code=lot.sku_code,
            sku_name=self.skus[lot.sku_code].name,
            bin_id=lot.bin_id,
            weight_kg=lot.weight_kg,
            inbound_date=lot.inbound_date,
            expiry_date=lot.expiry_date,
            reason=reason,
            witnesses=witnesses or "Quản lý kho & NV QC",
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        )
        self.disposals[req.id] = req
        self.log_audit(user, "Inventory", "Lập đề nghị hủy hàng (FR-INV-14)", req.lot_code, f"Lý do: {reason}")
        return asdict(req)

    def approve_disposal(self, user: Optional[UserAccount], disposal_id: str, approve: bool) -> dict:
        self.require_roles(user, {"admin", "manager"})
        req = self.disposals.get(disposal_id)
        if not req or req.status != "pending":
            raise ValueError("Phiếu hủy không ở trạng thái chờ duyệt.")
        if approve:
            lot = self.lots.get(req.lot_id)
            if lot:
                lot.status = "disposed"
                lot.weight_kg = 0.0
                lot.volume_m3 = 0.0
                lot.pallets = 0
                self._refresh_all_bin_statuses()
            req.status = "approved"
            req.approved_by = user.full_name
            # Update monthly disposal stats (FR-MIS-12)
            cur_m = self.monthly_disposal_history[-1]
            if "nhiệt" in req.reason.lower():
                cur_m["temp_damage"] += 1
            else:
                cur_m["expired"] += 1
            self.log_audit(user, "Inventory", "Phê duyệt tiêu hủy hàng (FR-INV-14)", req.lot_code, f"Giải phóng ô {req.bin_id}, trừ {req.weight_kg}kg")
        else:
            req.status = "rejected"
            self.log_audit(user, "Inventory", "Từ chối tiêu hủy", req.lot_code, "Giữ lô ở trạng thái cách ly")
        return asdict(req)

    # -----------------------------------------------------------------------
    # OUTBOUND MODULE (FR-OUT-01 .. FR-OUT-09 & FR-INV-07)
    # -----------------------------------------------------------------------
    def create_outbound_order(self, user: Optional[UserAccount], data: dict) -> dict:
        """FR-OUT-01 & FR-OUT-02: Create order & auto-assign FEFO lots."""
        self.require_roles(user, {"admin", "manager", "outbound"})
        order_code = data.get("order_code") or f"SO-2611-{uuid.uuid4().hex[:3].upper()}"
        if any(o.order_code == order_code for o in self.orders.values()):
            raise ValueError(f"Mã đơn '{order_code}' đã tồn tại (FR-OUT-01).")
        sku_code = data["sku_code"]
        if sku_code not in self.skus or not self.skus[sku_code].active:
            raise ValueError("Mã SKU không hợp lệ hoặc đã vô hiệu hóa.")
        qty = float(data["requested_weight_kg"])
        if qty <= 0:
            raise ValueError("Số lượng đặt hàng phải > 0.")

        order = OutboundOrder(
            id=f"ORD-{uuid.uuid4().hex[:5].upper()}",
            order_code=order_code,
            customer_name=data["customer_name"].strip(),
            customer_contact=data.get("customer_contact", "khachhang@example.vn"),
            sku_code=sku_code,
            requested_weight_kg=qty,
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        )
        self.orders[order.id] = order
        try:
            self.assign_fefo(user, order.id)
        except Exception:
            self.orders.pop(order.id, None)
            raise
        return asdict(order)

    def assign_fefo(self, user: Optional[UserAccount], order_id: str) -> dict:
        """FR-OUT-02: Filter available lots (exclude expired/quarantined/locked bins) and sort earliest expiry first."""
        self.require_roles(user, {"admin", "manager", "outbound"})
        order = self.orders.get(order_id)
        if not order:
            raise ValueError("Không tìm thấy đơn xuất.")

        reserved_by_lot: Dict[str, float] = {}
        for o in self.orders.values():
            if o.id != order.id and o.status in {"fefo_assigned", "picked", "packed", "handed_over"}:
                for ln in o.assigned_lots:
                    reserved_by_lot[ln["lot_id"]] = reserved_by_lot.get(ln["lot_id"], 0.0) + float(ln.get("take_kg", 0.0))

        available = []
        for lt in self.lots.values():
            if (
                lt.sku_code == order.sku_code
                and lt.status in {"normal", "near_expiry"}
                and self.bins[lt.bin_id].status != "quarantine"
            ):
                free_kg = round(lt.weight_kg - reserved_by_lot.get(lt.id, 0.0), 1)
                if free_kg > 0:
                    available.append((lt, free_kg))
        available.sort(key=lambda x: x[0].expiry_date)  # FEFO!
        total_avail = round(sum(free_kg for _, free_kg in available), 1)
        if total_avail < order.requested_weight_kg:
            raise ValueError(f"Không đủ tồn kho khả dụng FEFO cho {order.sku_code} (Cần {order.requested_weight_kg}kg, khả dụng {total_avail}kg).")

        remain = order.requested_weight_kg
        assigned = []
        for lt, free_kg in available:
            if remain <= 0:
                break
            take = round(min(remain, free_kg), 1)
            b = self.bins[lt.bin_id]
            assigned.append({
                "lot_id": lt.id,
                "lot_code": lt.lot_code,
                "bin_id": lt.bin_id,
                "zone_id": b.zone_id,
                "row_num": b.row_num,
                "level_num": b.level_num,
                "expiry_date": lt.expiry_date,
                "take_kg": take,
                "picked": False,
            })
            remain = round(remain - take, 1)

        order.assigned_lots = assigned
        order.status = "fefo_assigned"
        self.log_audit(user, "Outbound", "Đề xuất lô FEFO (FR-OUT-02)", order.order_code, f"Gán {len(assigned)} lô theo hạn dùng ngắn nhất")
        return asdict(order)

    def create_wave(self, user: Optional[UserAccount], order_ids: List[str], criteria: str = "sku") -> dict:
        """FR-OUT-03: Group >=2 pending/FEFO orders by SKU or Zone into a Picking Wave."""
        self.require_roles(user, {"admin", "manager", "outbound"})
        valid_orders = [self.orders[oid] for oid in order_ids if oid in self.orders and self.orders[oid].status in {"pending", "fefo_assigned"}]
        if len(valid_orders) < 2:
            raise ValueError("Cần ít nhất 2 đơn xuất hợp lệ để gom Wave (FR-OUT-03).")
        if criteria == "sku" and len({o.sku_code for o in valid_orders}) > 1:
            raise ValueError("Gom Wave theo tiêu chí SKU yêu cầu các đơn phải cùng mã SKU (FR-OUT-03).")
        for o in valid_orders:
            if o.status == "pending":
                self.assign_fefo(user, o.id)

        wave_id = f"WAVE-{uuid.uuid4().hex[:4].upper()}"
        for o in valid_orders:
            o.wave_id = wave_id
        self.waves[wave_id] = {
            "id": wave_id,
            "criteria": criteria,
            "order_ids": [o.id for o in valid_orders],
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        self.log_audit(user, "Outbound", "Gom đợt Wave Picking (FR-OUT-03)", wave_id, f"Gom {len(valid_orders)} đơn theo {criteria}")
        return self.waves[wave_id]

    def scan_pick_lot(self, user: Optional[UserAccount], order_id: str, scanned_lot_code: str) -> dict:
        """FR-OUT-05 & FR-INV-07: Scan barcode/QR to confirm pick; block & warn on wrong FEFO lot!"""
        self.require_roles(user, {"admin", "manager", "picker", "outbound"})
        order = self.orders.get(order_id)
        if not order or not order.assigned_lots:
            raise ValueError("Đơn chưa có Picking List FEFO.")
        next_line = next((ln for ln in order.assigned_lots if not ln["picked"]), None)
        if not next_line:
            raise ValueError("Đơn hàng đã lấy đủ toàn bộ kiện hàng.")

        code = _extract_qr_identifier(scanned_lot_code).strip().upper()
        # Check if scanned lot is expired or quarantined
        lot_obj = next((lt for lt in self.lots.values() if lt.lot_code == code), None)
        if lot_obj and lot_obj.status in {"expired", "quarantined"}:
            self.log_audit(user, "Outbound", "Chặn lấy hàng Hết hạn/Cách ly (FR-INV-07)", code, f"Đơn {order.order_code}")
            raise ValueError(f"CẢNH BÁO ĐỎ (FR-INV-07): Lô {code} đang ở trạng thái '{lot_obj.status}'! Tuyệt đối không xuất.")

        if code != next_line["lot_code"]:
            self.log_audit(user, "Outbound", "Cảnh báo quét sai lô FEFO (FR-INV-07)", order.order_code, f"Quét {code}, kỳ vọng FEFO {next_line['lot_code']}")
            raise ValueError(f"SAI LÔ FEFO (FR-INV-07): Bạn vừa quét '{code}', hệ thống yêu cầu lấy đúng lô FEFO '{next_line['lot_code']}' tại ô {next_line['bin_id']} (Tầng {next_line['level_num']})!")

        next_line["picked"] = True
        if all(ln["picked"] for ln in order.assigned_lots):
            order.status = "picked"
        self.log_audit(user, "Outbound", "Quét xác nhận lấy hàng (FR-OUT-05)", order.order_code, f"Đã lấy lô FEFO {code} ({next_line['take_kg']}kg) tại {next_line['bin_id']}")
        return asdict(order)

    def pack_order(self, user: Optional[UserAccount], order_id: str) -> dict:
        """FR-OUT-06: Confirm packing & generate shipping tracking QR."""
        self.require_roles(user, {"admin", "manager", "packer", "outbound"})
        order = self.orders.get(order_id)
        if not order or order.status != "picked":
            raise ValueError("Đơn hàng chưa lấy đủ kiện (FR-OUT-06).")
        order.tracking_code = f"AWB-{uuid.uuid4().hex[:6].upper()}"
        order.status = "packed"
        self.log_audit(user, "Outbound", "Đóng gói & Sinh vận đơn QR (FR-OUT-06)", order.order_code, f"Mã vận đơn {order.tracking_code}")
        qr_text = self._tracking_qr_text(order)
        qr_url = self._qr_url("order", order.tracking_code)
        return {**asdict(order), "tracking_qr_url": qr_url, "tracking_qr_content": qr_text, "tracking_qr_svg": generate_qr_svg(qr_url or qr_text, 96)}

    def handover_order(self, user: Optional[UserAccount], order_id: str, driver_name: str, signature: str, actual_kg: float) -> dict:
        """FR-OUT-07: Driver handover & electronic signature."""
        self.require_roles(user, {"admin", "manager", "outbound"})
        order = self.orders.get(order_id)
        if not order or order.status != "packed":
            raise ValueError("Đơn hàng chưa hoàn tất đóng gói (FR-OUT-07).")
        if not driver_name.strip() or not signature.strip():
            raise ValueError("Bắt buộc nhập tên tài xế và chữ ký xác nhận.")
        if abs(actual_kg - order.requested_weight_kg) > 0.1:
            raise ValueError(f"Số lượng bàn giao thực tế ({actual_kg}kg) không khớp đơn ({order.requested_weight_kg}kg). Tài xế từ chối ký.")
        order.driver_name = driver_name.strip()
        order.driver_signature = signature.strip()
        order.handover_actual_kg = actual_kg
        order.status = "handed_over"
        self.log_audit(user, "Outbound", "Ký biên bản bàn giao (FR-OUT-07)", order.order_code, f"Tài xế {driver_name} đã ký nhận {actual_kg}kg")
        return asdict(order)

    def confirm_shipped(self, user: Optional[UserAccount], order_id: str) -> dict:
        """FR-OUT-08, FR-OUT-09, NFR-OUT-03: Only outbound/manager can finalize & deduct stock."""
        self.require_roles(user, {"outbound", "manager", "admin"})
        order = self.orders.get(order_id)
        if not order:
            raise ValueError("Không tìm thấy đơn xuất.")
        if order.status == "shipped":
            return asdict(order)
        if order.status != "handed_over":
            raise ValueError("Đơn chưa có biên bản bàn giao đã ký của tài xế (FR-OUT-09).")

        # Pre-validate all lots before deducting any stock (atomic check)
        for ln in order.assigned_lots:
            lot = self.lots.get(ln["lot_id"])
            if not lot or lot.status in {"quarantined", "expired", "disposed"} or lot.weight_kg < ln["take_kg"] - 1e-6:
                raise ValueError(f"Lô {ln.get('lot_code', ln.get('lot_id'))} không đủ tồn khả dụng để xuất, đã hoàn tác giao dịch.")

        # Deduct inventory via FR-INV-04
        for ln in order.assigned_lots:
            lot = self.lots.get(ln["lot_id"])
            if lot:
                self.apply_inventory_change(user, "OUTBOUND", lot, ln["take_kg"], f"Xuất kho đơn {order.order_code}")

        order.status = "shipped"
        order.shipped_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        order.notified_customer = True
        msg = f"[Email/SMS Giả lập -> {order.customer_contact}] Đơn hàng {order.order_code} (Vận đơn {order.tracking_code}) ĐÃ XUẤT KHO lúc {order.shipped_at}."
        self.notifications_log.insert(0, {"timestamp": order.shipped_at, "customer": order.customer_name, "contact": order.customer_contact, "message": msg})
        self.log_audit(user, "Outbound", "Xác nhận xuất kho & Thông báo KH (FR-OUT-08/09)", order.order_code, msg)
        return asdict(order)

    # -----------------------------------------------------------------------
    # MIS & ADMIN MODULE (FR-MIS-01 .. FR-MIS-17)
    # -----------------------------------------------------------------------
    def get_zone_fill_pct(self, zone_id: str) -> float:
        z_bins = [self.get_bin_metrics(bid) for bid, b in self.bins.items() if b.zone_id == zone_id and b.max_weight_kg > 0]
        if not z_bins:
            return 0.0
        used_w = sum(m["used_weight_kg"] for m in z_bins)
        max_w = sum(m["max_weight_kg"] for m in z_bins)
        used_v = sum(m["used_volume_m3"] for m in z_bins)
        max_v = sum(m["max_volume_m3"] for m in z_bins)
        return round(max(used_w / max_w, used_v / max_v) * 100, 1)

    def simulate_zone_temp(self, user: Optional[UserAccount], zone_id: str, new_temp: Optional[float] = None, source: str = "admin_demo") -> dict:
        """FR-MIS-09: Update zone & bin temps (admin demo override or periodic sim)."""
        if source == "admin_demo":
            self.require_roles(user, {"admin"})
        z = self.zones.get(zone_id)
        if not z:
            raise ValueError("Không tìm thấy khu vực.")
        if new_temp is None:
            import random
            new_temp = round(z.target_temp + random.uniform(-0.8, 0.8), 1)
        if new_temp < -50 or new_temp > 50:
            raise ValueError("Nhiệt độ mô phỏng ngoài thang đo (-50°C ~ 50°C).")

        z.current_temp = round(new_temp, 1)
        in_range = z.temp_min <= z.current_temp <= z.temp_max
        if not in_range:
            z.temp_anomaly_count += 1
        for b in self.bins.values():
            if b.zone_id == zone_id:
                b.current_temp = z.current_temp
        rec = TempRecord(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), zone_id, z.current_temp, in_range, source)
        self.temp_history.insert(0, rec)
        self.temp_history = self.temp_history[:60]
        if user:
            self.log_audit(user, "MIS", "Chỉnh nhiệt độ mô phỏng (FR-MIS-09)", zone_id, f"Nhiệt độ {z.current_temp}°C ({'Đạt' if in_range else 'VƯỢT NGƯỠNG'})")
        return asdict(rec)

    def compute_bottlenecks(self) -> Dict[str, Any]:
        """FR-MIS-14 & FR-MIS-15: Calculate metrics & classify 3 bottleneck types."""
        results = []
        th = self.bottleneck_thresholds
        for z_id, z in self.zones.items():
            fill = self.get_zone_fill_pct(z_id)
            avg_ops = round((z.avg_putaway_sec + z.avg_pick_sec) / 2, 1)
            temp_out = not (z.temp_min <= z.current_temp <= z.temp_max)
            anomalies = z.temp_anomaly_count + (1 if temp_out else 0)

            types = []
            if fill >= th["fill_pct"]:
                types.append("Quá tải sức chứa")
            if avg_ops > th["ops_sec"]:
                types.append("Ùn tắc vận hành")
            if anomalies >= th["temp_anomalies"] or temp_out:
                types.append("Bất thường nhiệt độ")

            results.append({
                "zone_id": z_id,
                "zone_name": z.name,
                "fill_pct": fill,
                "avg_putaway_sec": z.avg_putaway_sec,
                "avg_pick_sec": z.avg_pick_sec,
                "avg_ops_sec": avg_ops,
                "temp_anomaly_count": anomalies,
                "current_temp": z.current_temp,
                "bottleneck_types": types,
                "has_bottleneck": len(types) > 0,
            })

        return {
            "dock_avg_receiving_sec": self.avg_receiving_dock_sec,
            "thresholds": th,
            "zones": results,
        }

    def compute_rebalance_and_consolidation(self) -> Dict[str, Any]:
        """Load balance overloaded bins (>=80%) + FR-INV-11 low-fill (<30%) consolidation."""
        all_m = [self.get_bin_metrics(bid) for bid in self.bins]
        rebalance = []
        consolidation = []

        for z_id, z in self.zones.items():
            z_bins = [m for m in all_m if m["zone_id"] == z_id and m["configured"] and m["status"] != "quarantine"]
            over = [m for m in z_bins if m["fill_pct"] >= 80]
            under = sorted([m for m in z_bins if m["fill_pct"] < 55], key=lambda x: x["fill_pct"])
            for src in over:
                if not under or not src["lots"]:
                    continue
                for lt in src["lots"]:
                    sku = self.skus[lt["sku_code"]]
                    for tgt in under:
                        if tgt["id"] == src["id"]:
                            continue
                        if tgt["used_weight_kg"] + lt["weight_kg"] <= tgt["max_weight_kg"] and tgt["used_volume_m3"] + lt["volume_m3"] <= tgt["max_volume_m3"]:
                            conflict, _ = self._has_cross_contamination(self.bins[tgt["id"]], sku)
                            if not conflict:
                                rebalance.append({
                                    "zone_id": z_id,
                                    "lot_id": lt["id"],
                                    "lot_code": lt["lot_code"],
                                    "sku_name": lt["sku_name"],
                                    "weight_kg": lt["weight_kg"],
                                    "from_bin": src["id"],
                                    "from_fill": src["fill_pct"],
                                    "to_bin": tgt["id"],
                                    "to_fill": tgt["fill_pct"],
                                })
                                break
                    break

            # FR-INV-11: Low fill (<30% but >0%)
            low_bins = [m for m in z_bins if 0 < m["fill_pct"] < 30 and m["lots"]]
            if len(low_bins) >= 2:
                src_l, tgt_l = low_bins[0], low_bins[1]
                lt0 = src_l["lots"][0]
                sku0 = self.skus[lt0["sku_code"]]
                conflict, _ = self._has_cross_contamination(self.bins[tgt_l["id"]], sku0)
                if not conflict and tgt_l["used_weight_kg"] + lt0["weight_kg"] <= tgt_l["max_weight_kg"]:
                    consolidation.append({
                        "zone_id": z_id,
                        "lot_id": lt0["id"],
                        "lot_code": lt0["lot_code"],
                        "sku_name": lt0["sku_name"],
                        "weight_kg": lt0["weight_kg"],
                        "from_bin": src_l["id"],
                        "from_fill": src_l["fill_pct"],
                        "to_bin": tgt_l["id"],
                        "to_fill": tgt_l["fill_pct"],
                    })
            elif len(low_bins) == 1:
                src_l = low_bins[0]
                lt0 = src_l["lots"][0]
                consolidation.append({
                    "zone_id": z_id,
                    "lot_id": lt0["id"],
                    "lot_code": lt0["lot_code"],
                    "sku_name": lt0["sku_name"],
                    "weight_kg": lt0["weight_kg"],
                    "from_bin": src_l["id"],
                    "from_fill": src_l["fill_pct"],
                    "to_bin": "",
                    "to_fill": 0,
                })

        return {"rebalance": rebalance, "low_fill_consolidation": consolidation}

    def compute_alerts(self) -> List[dict]:
        alerts = []
        # 1. Zone & Bin overload (>=80%, FR-MIS-11) & Temp anomalies (FR-MIS-09)
        for z_id, z in self.zones.items():
            fill = self.get_zone_fill_pct(z_id)
            if fill >= 80:
                aid = f"ZONE-OVER-{z_id}"
                alerts.append({
                    "id": aid,
                    "severity": "critical" if fill >= 90 else "warning",
                    "type": "overload",
                    "title": f"Khu {z_id} đạt mức lấp đầy {fill}% (≥80%)",
                    "message": f"{z.name} cần cân bằng tải hoặc điều phối sang khu khác (FR-MIS-11).",
                    "target_id": z_id,
                    "acknowledged": aid in self.acknowledged_alerts,
                })
            if not (z.temp_min <= z.current_temp <= z.temp_max):
                aid = f"ZONE-TEMP-{z_id}"
                alerts.append({
                    "id": aid,
                    "severity": "critical",
                    "type": "temperature",
                    "title": f"Bất thường nhiệt độ tại {z.name}",
                    "message": f"Nhiệt độ hiện tại {z.current_temp}°C (Chuẩn: {z.temp_min}°C ~ {z.temp_max}°C).",
                    "target_id": z_id,
                    "acknowledged": aid in self.acknowledged_alerts,
                })

        # 2. Safety Stock alerts (FR-INV-06)
        for sku_code, sku in self.skus.items():
            if not sku.active:
                continue
            total_avail = sum(
                lt.weight_kg for lt in self.lots.values()
                if lt.sku_code == sku_code and lt.status in {"normal", "near_expiry"} and self.bins[lt.bin_id].status != "quarantine"
            )
            if total_avail <= sku.safety_stock_kg:
                aid = f"SAFETY-{sku_code}"
                alerts.append({
                    "id": aid,
                    "severity": "critical",
                    "type": "safety_stock",
                    "title": f"Chạm ngưỡng Safety Stock: {sku.name}",
                    "message": f"Tồn khả dụng {total_avail}kg ≤ ngưỡng an toàn {sku.safety_stock_kg}kg (FR-INV-06).",
                    "target_id": sku_code,
                    "acknowledged": aid in self.acknowledged_alerts,
                })

        # 3. Expiry alerts (FR-INV-03)
        for lt in self.lots.values():
            if lt.status in {"near_expiry", "expired"} and lt.weight_kg > 0:
                days = self._days_to_expiry(lt.expiry_date)
                aid = f"EXP-{lt.id}"
                alerts.append({
                    "id": aid,
                    "severity": "critical" if days <= 0 else "warning",
                    "type": "expiry",
                    "title": f"{'HẾT HẠN' if days <= 0 else 'Cận Date'}: {lt.lot_code}",
                    "message": f"{self.skus[lt.sku_code].name} tại {lt.bin_id} ({lt.weight_kg}kg) — {'Quá hạn ' + str(abs(days)) + ' ngày' if days <= 0 else 'Còn ' + str(days) + ' ngày'}.",
                    "target_id": lt.bin_id,
                    "acknowledged": aid in self.acknowledged_alerts,
                })

        alerts.sort(key=lambda a: (a["acknowledged"], 0 if a["severity"] == "critical" else 1))
        return alerts

    # Admin Core Config (NFR-MIS-06: Admin only)
    def admin_update_bin_capacity(self, user: Optional[UserAccount], bin_id: str, max_w: float, max_v: float) -> dict:
        self.require_roles(user, {"admin"})
        b = self.bins.get(bin_id)
        if not b:
            raise ValueError("Ô kệ chưa được khai báo.")
        if max_w <= 0 or max_v <= 0:
            raise ValueError("Khối lượng và thể tích tối đa phải > 0.")
        m = self.get_bin_metrics(bin_id)
        if max_w < m["used_weight_kg"] or max_v < m["used_volume_m3"]:
            raise ValueError(f"Giới hạn mới ({max_w}kg / {max_v}m³) thấp hơn lượng hàng đang lưu ({m['used_weight_kg']}kg / {m['used_volume_m3']}m³)!")
        b.max_weight_kg = max_w
        b.max_volume_m3 = max_v
        self._refresh_all_bin_statuses()
        self.log_audit(user, "Admin", "Cấu hình sức chứa ô kệ (FR-MIS-07)", bin_id, f"Max {max_w}kg / {max_v}m³")
        return self.get_bin_metrics(bin_id)

    def admin_update_zone_temp(self, user: Optional[UserAccount], zone_id: str, t_min: float, t_max: float) -> dict:
        self.require_roles(user, {"admin"})
        z = self.zones.get(zone_id)
        if not z:
            raise ValueError("Khu vực không tồn tại.")
        if t_min >= t_max or t_min < -50 or t_max > 30:
            raise ValueError("Dải nhiệt độ không hợp lệ.")
        z.temp_min = t_min
        z.temp_max = t_max
        self.log_audit(user, "Admin", "Cấu hình dải nhiệt khu vực (FR-MIS-08)", zone_id, f"Chuẩn {t_min}°C ~ {t_max}°C")
        return asdict(z)

    def admin_create_bin(self, user: Optional[UserAccount], zone_id: str, row_num: int, level_num: int, col_num: int, max_w: float, max_v: float) -> dict:
        self.require_roles(user, {"admin"})
        if zone_id not in self.zones:
            raise ValueError("Khu vực không tồn tại.")
        bid = f"{zone_id}{row_num}-T{level_num}-0{col_num}"
        if bid in self.bins:
            raise ValueError(f"Mã vị trí {bid} đã tồn tại (FR-MIS-16).")
        b = BinLocation(
            id=bid,
            zone_id=zone_id,
            row_num=row_num,
            level_num=level_num,
            col_num=col_num,
            door_distance=(row_num - 1) * 2 + col_num,
            max_weight_kg=max_w,
            max_volume_m3=max_v,
            current_temp=self.zones[zone_id].current_temp,
            qr_code=f"QR-BIN-{bid}",
        )
        self.bins[bid] = b
        self.log_audit(user, "Admin", "Khai báo ô kệ mới & Sinh QR (FR-MIS-16)", bid, f"Khu {zone_id}, Tầng {level_num}, Max {max_w}kg")
        return self.get_bin_metrics(bid)

    def admin_manage_user(self, user: Optional[UserAccount], data: dict) -> dict:
        """FR-MIS-04 & FR-MIS-06."""
        self.require_roles(user, {"admin", "manager"})
        action = data.get("action", "create")
        if action == "lock":
            self.require_roles(user, {"admin"})
            target_id = data["user_id"]
            if target_id == user.id:
                raise ValueError("Không được phép tự khóa tài khoản của chính mình (FR-MIS-06).")
            target = self.users.get(target_id)
            if not target:
                raise ValueError("Không tìm thấy tài khoản.")
            if target.status == "locked":
                target.status = "active"
                self.log_audit(user, "Admin", "Mở khóa tài khoản", target.id, f"Mở khóa {target.username}")
            else:
                target.status = "locked"
                # Revoke all active sessions immediately!
                for tok in [t for t, s in self.sessions.items() if s.user_id == target_id]:
                    del self.sessions[tok]
                self.log_audit(user, "Admin", "Khóa tài khoản & Thu hồi phiên (FR-MIS-06)", target.id, f"Lý do: {data.get('reason', 'Vi phạm bảo mật')}")
            return {"id": target.id, "status": target.status}

        # Create or update role
        new_role = data["role"]
        if new_role == "admin" and user.role != "admin":
            raise PermissionError("Quản lý kho không được phép gán vai trò Quản trị viên (FR-MIS-04).")
        uname = data["username"].strip()
        if any(u.username == uname for u in self.users.values()):
            raise ValueError(f"Tên đăng nhập '{uname}' đã tồn tại.")
        uid = f"U{len(self.users)+1:02d}"
        new_u = UserAccount(
            id=uid,
            username=uname,
            full_name=data["full_name"].strip(),
            email=data.get("email", f"{uname}@frostflow.vn"),
            role=new_role,
            password_hash=hash_password(data.get("password", "123456")),
        )
        self.users[uid] = new_u
        self.log_audit(user, "Admin", "Tạo tài khoản & Gán quyền (FR-MIS-04)", uid, f"{uname} -> {ROLE_LABELS.get(new_role, new_role)}")
        return {"id": uid, "username": uname, "role": new_role}

    def search_inventory(self, keyword: str = "", zone_id: str = "") -> List[dict]:
        """FR-INV-13 & NFR-INV-01 (<2s detailed lookup)."""
        kw = keyword.strip().lower()
        res = []
        for lt in self.lots.values():
            if lt.status == "inactive" or lt.weight_kg <= 0:
                continue
            sku = self.skus.get(lt.sku_code)
            b = self.bins.get(lt.bin_id)
            if zone_id and b and b.zone_id != zone_id:
                continue
            if kw:
                hay = f"{lt.lot_code} {lt.sku_code} {sku.name if sku else ''} {lt.bin_id}".lower()
                if kw not in hay:
                    continue
            res.append({
                **asdict(lt),
                "sku_name": sku.name if sku else lt.sku_code,
                "food_group": self.food_groups.get(sku.food_group, "") if sku else "",
                "abc_class": sku.abc_class if sku else "B",
                "zone_id": b.zone_id if b else "",
                "row_num": b.row_num if b else 1,
                "level_num": b.level_num if b else 1,
                "bin_quarantined": (b.status == "quarantine") if b else False,
                "days_to_expiry": self._days_to_expiry(lt.expiry_date),
                "days_in_storage": self._days_in_storage(lt.inbound_date),
                "qr_url": self._qr_url("lot", lt.lot_code),
                "qr_content": self._lot_qr_text(lt),
                "qr_svg": "",
            })
        res.sort(key=lambda x: x["days_to_expiry"])
        return res

    def get_aging_rows(self, min_days: int = 90) -> List[dict]:
        """FR-INV-12: Lots stored > min_days."""
        rows = []
        for lt in self.lots.values():
            if lt.status in {"disposed", "inactive"} or lt.weight_kg <= 0:
                continue
            age = self._days_in_storage(lt.inbound_date)
            if age > min_days:
                sku = self.skus.get(lt.sku_code)
                rows.append({
                    "sku_code": lt.sku_code,
                    "sku_name": sku.name if sku else lt.sku_code,
                    "lot_code": lt.lot_code,
                    "bin_id": lt.bin_id,
                    "inbound_date": lt.inbound_date,
                    "days_in_storage": age,
                    "weight_kg": lt.weight_kg,
                    "expiry_date": lt.expiry_date,
                    "status": lt.status,
                })
        return rows

    def get_snapshot(self, user: Optional[UserAccount]) -> Dict[str, Any]:
        """Compile full dashboard snapshot (<3s per NFR-MIS-02)."""
        self._cleanup_expired_reservations()
        bins_m = [self.get_bin_metrics(bid) for bid in sorted(self.bins.keys())]
        conf_bins = [m for m in bins_m if m["configured"]]
        total_w = round(sum(m["used_weight_kg"] for m in conf_bins), 1)
        max_w = round(sum(m["max_weight_kg"] for m in conf_bins), 1)
        total_v = round(sum(m["used_volume_m3"] for m in conf_bins), 2)
        max_v = round(sum(m["max_volume_m3"] for m in conf_bins), 2)
        fill_rate = round(max(total_w / max_w, total_v / max_v) * 100, 1) if max_w > 0 and max_v > 0 else 0.0

        aisle_labels = {
            "A": {1: "Dãy A1: Thịt & Hải sản sống đông", 2: "Dãy A2: Đồ đông lạnh đóng gói"},
            "B": {1: "Dãy B1: Thịt sống tươi", 2: "Dãy B2: Sữa & Trứng", 3: "Dãy B3: Đồ ăn liền (DELI)"},
            "C": {1: "Dãy C1: Rau lá & Quả tươi", 2: "Dãy C2: Nông sản bảo quản mát"},
        }
        zones_data = []
        for z_id, z in self.zones.items():
            z_bins = [m for m in bins_m if m["zone_id"] == z_id]
            z_fill = self.get_zone_fill_pct(z_id)
            zones_data.append({
                **asdict(z),
                "fill_pct": z_fill,
                "in_temp_range": z.temp_min <= z.current_temp <= z.temp_max,
                "aisle_labels": aisle_labels.get(z_id, {}),
                "bins": z_bins,
            })

        sku_summary = []
        for sc, s in self.skus.items():
            avail = round(sum(
                lt.weight_kg for lt in self.lots.values()
                if lt.sku_code == sc and lt.status in {"normal", "near_expiry"} and self.bins[lt.bin_id].status != "quarantine"
            ), 1)
            sku_summary.append({
                **asdict(s),
                "food_group_label": self.food_groups.get(s.food_group, s.food_group),
                "incompatible_groups": sorted(list(self.incompatibility_matrix.get(s.food_group, set()))),
                "available_kg": avail,
                "below_safety": s.active and avail <= s.safety_stock_kg,
            })

        alerts = self.compute_alerts()
        bottlenecks = self.compute_bottlenecks()
        rebal = self.compute_rebalance_and_consolidation()
        role = user.role if user else ""
        can_orders = role in {"admin", "manager", "outbound", "picker", "packer", "director"}
        can_audit = role in {"admin", "manager", "accountant", "director"}
        can_users = role in {"admin", "manager"}

        return {
            "user": {
                "id": user.id,
                "username": user.username,
                "full_name": user.full_name,
                "role": user.role,
                "role_label": ROLE_LABELS.get(user.role, user.role),
            } if user else None,
            "kpi": {
                "total_weight_kg": total_w,
                "max_weight_kg": max_w,
                "total_volume_m3": total_v,
                "max_volume_m3": max_v,
                "fill_rate_pct": fill_rate,
                "active_alerts": sum(1 for a in alerts if not a["acknowledged"]),
                "bottleneck_zones": sum(1 for b in bottlenecks["zones"] if b["has_bottleneck"]),
                "safety_violations": sum(1 for s in sku_summary if s["below_safety"]),
                "expiring_lots": sum(1 for lt in self.lots.values() if lt.status in {"near_expiry", "expired"} and lt.weight_kg > 0),
            },
            "zones": zones_data,
            "skus": sku_summary,
            "food_groups": self.food_groups,
            "incompatibility_matrix": {k: sorted(list(v)) for k, v in self.incompatibility_matrix.items()},
            "asns": [{**asdict(a), "qr_url": self._qr_url("lot", a.lot_code), "qr_content": self._asn_qr_text(a), "qr_svg": ""} for a in reversed(list(self.asns.values()))],
            "inventory": self.search_inventory(),
            "orders": [
                {
                    **asdict(o),
                    "sku_name": self.skus[o.sku_code].name if o.sku_code in self.skus else o.sku_code,
                    "tracking_qr_url": self._qr_url("order", o.tracking_code) if o.tracking_code else "",
                    "tracking_qr_content": self._tracking_qr_text(o) if o.tracking_code else "",
                    "tracking_qr_svg": "",
                }
                for o in reversed(list(self.orders.values()))
            ] if can_orders else [],
            "waves": list(self.waves.values()) if can_orders else [],
            "cycle_counts": [asdict(t) for t in reversed(list(self.cycle_counts.values()))],
            "disposals": [asdict(d) for d in reversed(list(self.disposals.values()))],
            "transfers": [asdict(tr) for tr in reversed(list(self.transfers.values()))],
            "rebalance": rebal["rebalance"],
            "low_fill_consolidation": rebal["low_fill_consolidation"],
            "alerts": alerts,
            "bottlenecks": bottlenecks,
            "putaway_weights": self.putaway_weights,
            "temp_history": [asdict(t) for t in self.temp_history[:16]],
            "monthly_disposal_history": self.monthly_disposal_history,
            "notifications_log": self.notifications_log[:10] if can_orders else [],
            "audit_logs": [asdict(a) for a in self.audit_logs[:60]] if can_audit else [],
            "users": [
                {
                    "id": u.id,
                    "username": u.username,
                    "full_name": u.full_name,
                    "email": u.email,
                    "role": u.role,
                    "role_label": ROLE_LABELS.get(u.role, u.role),
                    "status": u.status,
                    "is_locked": u.status == "locked",
                    "active_sessions": sum(1 for s in self.sessions.values() if s.user_id == u.id),
                }
                for u in self.users.values()
            ] if can_users else [],
            "role_labels": ROLE_LABELS,
            "session_timeout_minutes": self.session_timeout_minutes,
        }
