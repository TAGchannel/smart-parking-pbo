"""Core domain classes for the Smart Parking PBO project."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from contextlib import contextmanager
from datetime import datetime
from math import ceil
from pathlib import Path
import sqlite3
from typing import Optional


DB_PATH = Path(__file__).with_name("parking.db")
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"


class ParkingError(Exception):
    """Base exception for parking business-rule errors."""


class ValidationError(ParkingError):
    """Raised when user input is invalid."""


class NoAvailableSlotError(ParkingError):
    """Raised when no parking slot is available."""


class ActiveTicketExistsError(ParkingError):
    """Raised when a vehicle is already parked."""


class TicketNotFoundError(ParkingError):
    """Raised when an active ticket cannot be found."""


class Vehicle(ABC):
    """Abstract vehicle class. Subclasses define their own hourly rate."""

    def __init__(self, plate_number: str):
        plate = " ".join(plate_number.upper().split())
        if not plate or len(plate) > 12:
            raise ValidationError("Nomor polisi wajib diisi (maksimal 12 karakter).")
        self.__plate_number = plate

    @property
    def plate_number(self) -> str:
        return self.__plate_number

    @property
    @abstractmethod
    def vehicle_type(self) -> str:
        """Return the human-readable vehicle type."""

    @property
    @abstractmethod
    def hourly_rate(self) -> int:
        """Return the hourly parking rate in rupiah."""

    def calculate_fee(self, duration_hours: int) -> int:
        if duration_hours < 1:
            raise ValidationError("Durasi parkir minimal 1 jam.")
        return duration_hours * self.hourly_rate


class Car(Vehicle):
    @property
    def vehicle_type(self) -> str:
        return "Mobil"

    @property
    def hourly_rate(self) -> int:
        return 5000


class Motorcycle(Vehicle):
    @property
    def vehicle_type(self) -> str:
        return "Motor"

    @property
    def hourly_rate(self) -> int:
        return 3000


def create_vehicle(vehicle_type: str, plate_number: str) -> Vehicle:
    """Factory function that returns the correct Vehicle subclass."""
    normalized = vehicle_type.strip().lower()
    if normalized in {"mobil", "car"}:
        return Car(plate_number)
    if normalized in {"motor", "motorcycle"}:
        return Motorcycle(plate_number)
    raise ValidationError("Jenis kendaraan harus Mobil atau Motor.")


@dataclass(frozen=True)
class ParkingSlot:
    slot_code: str
    status: str

    @property
    def is_available(self) -> bool:
        return self.status == "AVAILABLE"


@dataclass
class ParkingTicket:
    ticket_id: int
    plate_number: str
    vehicle_type: str
    slot_code: str
    checkin_at: datetime
    checkout_at: Optional[datetime] = None
    duration_hours: Optional[int] = None
    fee: Optional[int] = None


class ParkingRepository:
    """SQLite persistence layer; all SQL statements are parameterized."""

    def __init__(self, db_path: Path | str = DB_PATH):
        self.db_path = str(db_path)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def connection(self):
        """Yield a connection, commit on success, rollback on error, always close."""
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.connection() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS parking_slots (
                slot_code TEXT PRIMARY KEY,
                status TEXT NOT NULL CHECK(status IN ('AVAILABLE', 'OCCUPIED'))
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS parking_tickets (
                ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate_number TEXT NOT NULL,
                vehicle_type TEXT NOT NULL CHECK(vehicle_type IN ('Mobil', 'Motor')),
                slot_code TEXT NOT NULL REFERENCES parking_slots(slot_code),
                checkin_at TEXT NOT NULL,
                checkout_at TEXT,
                duration_hours INTEGER,
                fee INTEGER
            )""")
            existing = conn.execute("SELECT COUNT(*) AS total FROM parking_slots").fetchone()["total"]
            if existing == 0:
                conn.executemany(
                    "INSERT INTO parking_slots(slot_code, status) VALUES (?, 'AVAILABLE')",
                    [(f"A{i:02d}",) for i in range(1, 13)],
                )

    def create_ticket(self, vehicle: Vehicle, now: datetime) -> ParkingTicket:
        with self.connection() as conn:
            active = conn.execute(
                "SELECT ticket_id FROM parking_tickets WHERE plate_number = ? AND checkout_at IS NULL",
                (vehicle.plate_number,),
            ).fetchone()
            if active:
                raise ActiveTicketExistsError("Kendaraan ini masih tercatat berada di area parkir.")

            slot = conn.execute(
                "SELECT slot_code FROM parking_slots WHERE status = 'AVAILABLE' ORDER BY slot_code LIMIT 1"
            ).fetchone()
            if not slot:
                raise NoAvailableSlotError("Maaf, seluruh slot parkir sedang terisi.")

            slot_code = slot["slot_code"]
            cursor = conn.execute(
                "INSERT INTO parking_tickets(plate_number, vehicle_type, slot_code, checkin_at) VALUES (?, ?, ?, ?)",
                (vehicle.plate_number, vehicle.vehicle_type, slot_code, now.strftime(DATETIME_FORMAT)),
            )
            conn.execute("UPDATE parking_slots SET status = 'OCCUPIED' WHERE slot_code = ?", (slot_code,))
            ticket_id = cursor.lastrowid
        return ParkingTicket(ticket_id, vehicle.plate_number, vehicle.vehicle_type, slot_code, now)

    def checkout_ticket(self, ticket_id: int, now: datetime) -> ParkingTicket:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM parking_tickets WHERE ticket_id = ? AND checkout_at IS NULL", (ticket_id,)
            ).fetchone()
            if not row:
                raise TicketNotFoundError("Tiket aktif tidak ditemukan. Periksa kembali ID tiket.")

            vehicle = create_vehicle(row["vehicle_type"], row["plate_number"])
            checkin = datetime.strptime(row["checkin_at"], DATETIME_FORMAT)
            elapsed_seconds = max(0, int((now - checkin).total_seconds()))
            duration_hours = max(1, ceil(elapsed_seconds / 3600))
            fee = vehicle.calculate_fee(duration_hours)
            conn.execute(
                "UPDATE parking_tickets SET checkout_at = ?, duration_hours = ?, fee = ? WHERE ticket_id = ?",
                (now.strftime(DATETIME_FORMAT), duration_hours, fee, ticket_id),
            )
            conn.execute("UPDATE parking_slots SET status = 'AVAILABLE' WHERE slot_code = ?", (row["slot_code"],))

        return ParkingTicket(
            ticket_id, row["plate_number"], row["vehicle_type"], row["slot_code"],
            checkin, now, duration_hours, fee
        )

    def get_slots(self) -> list[ParkingSlot]:
        with self.connection() as conn:
            rows = conn.execute("SELECT slot_code, status FROM parking_slots ORDER BY slot_code").fetchall()
        return [ParkingSlot(row["slot_code"], row["status"]) for row in rows]

    def get_ticket(self, ticket_id: int) -> Optional[dict]:
        """Return one parking ticket for viewing or printing, whether active or completed."""
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM parking_tickets WHERE ticket_id = ?", (ticket_id,)
            ).fetchone()
        return dict(row) if row else None

    def get_active_tickets(self) -> list[dict]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM parking_tickets WHERE checkout_at IS NULL ORDER BY checkin_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def get_history(self, limit: int = 30) -> list[dict]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM parking_tickets WHERE checkout_at IS NOT NULL ORDER BY checkout_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_statistics(self) -> dict:
        with self.connection() as conn:
            slots = conn.execute(
                "SELECT COUNT(*) AS total, SUM(CASE WHEN status='OCCUPIED' THEN 1 ELSE 0 END) AS occupied FROM parking_slots"
            ).fetchone()
            active = conn.execute("SELECT COUNT(*) AS total FROM parking_tickets WHERE checkout_at IS NULL").fetchone()
            revenue = conn.execute("SELECT COALESCE(SUM(fee), 0) AS total FROM parking_tickets").fetchone()
            transactions = conn.execute("SELECT COUNT(*) AS total FROM parking_tickets WHERE checkout_at IS NOT NULL").fetchone()
        occupied = slots["occupied"] or 0
        return {
            "total_slots": slots["total"],
            "occupied_slots": occupied,
            "available_slots": slots["total"] - occupied,
            "active_vehicles": active["total"],
            "revenue": revenue["total"],
            "completed_transactions": transactions["total"],
        }


class ParkingService:
    """Application service that coordinates vehicles, tickets, and storage."""

    def __init__(self, repository: Optional[ParkingRepository] = None):
        self.repository = repository or ParkingRepository()

    def vehicle_entry(self, vehicle_type: str, plate_number: str) -> ParkingTicket:
        vehicle = create_vehicle(vehicle_type, plate_number)
        return self.repository.create_ticket(vehicle, datetime.now())

    def vehicle_exit(self, ticket_id: int) -> ParkingTicket:
        if ticket_id <= 0:
            raise ValidationError("ID tiket harus berupa angka positif.")
        return self.repository.checkout_ticket(ticket_id, datetime.now())

    def get_ticket(self, ticket_id: int) -> Optional[dict]:
        if ticket_id <= 0:
            raise ValidationError("ID tiket harus berupa angka positif.")
        return self.repository.get_ticket(ticket_id)

    def dashboard_data(self) -> dict:
        return {
            "statistics": self.repository.get_statistics(),
            "slots": self.repository.get_slots(),
            "active_tickets": self.repository.get_active_tickets(),
            "history": self.repository.get_history(8),
        }
