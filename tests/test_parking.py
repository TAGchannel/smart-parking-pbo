import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from parking_core import (
    ActiveTicketExistsError, Car, Motorcycle, NoAvailableSlotError,
    ParkingRepository, ParkingService, TicketNotFoundError, ValidationError,
)


class ParkingCoreTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        db = Path(self.tempdir.name) / "test_parking.db"
        self.repo = ParkingRepository(db)
        self.service = ParkingService(self.repo)

    def tearDown(self):
        self.tempdir.cleanup()

    def test_vehicle_rates_and_polymorphism(self):
        self.assertEqual(Car("L 1234 AB").calculate_fee(2), 10000)
        self.assertEqual(Motorcycle("L 4321 CD").calculate_fee(2), 6000)

    def test_entry_assigns_slot(self):
        ticket = self.service.vehicle_entry("Mobil", "L 1234 AB")
        self.assertEqual(ticket.slot_code, "A01")
        self.assertEqual(self.repo.get_statistics()["available_slots"], 11)

    def test_duplicate_active_plate_is_rejected(self):
        self.service.vehicle_entry("Motor", "L 1111 AA")
        with self.assertRaises(ActiveTicketExistsError):
            self.service.vehicle_entry("Motor", "L 1111 AA")

    def test_checkout_calculates_minimum_one_hour(self):
        start = datetime.now() - timedelta(minutes=20)
        vehicle = Car("L 2222 BB")
        ticket = self.repo.create_ticket(vehicle, start)
        result = self.repo.checkout_ticket(ticket.ticket_id, datetime.now())
        self.assertEqual(result.duration_hours, 1)
        self.assertEqual(result.fee, 5000)
        self.assertEqual(self.repo.get_statistics()["available_slots"], 12)

    def test_checkout_rounds_partial_hour_up(self):
        start = datetime.now() - timedelta(hours=1, minutes=10)
        ticket = self.repo.create_ticket(Motorcycle("L 5555 EE"), start)
        result = self.repo.checkout_ticket(ticket.ticket_id, datetime.now())
        self.assertEqual(result.duration_hours, 2)
        self.assertEqual(result.fee, 6000)

    def test_invalid_vehicle_type(self):
        with self.assertRaises(ValidationError):
            self.service.vehicle_entry("Bus", "L 3333 CC")

    def test_unknown_ticket(self):
        with self.assertRaises(TicketNotFoundError):
            self.service.vehicle_exit(9999)

    def test_ticket_can_be_retrieved_for_e_ticket_view(self):
        created = self.service.vehicle_entry("Motor", "L 7777 ZZ")
        ticket = self.service.get_ticket(created.ticket_id)
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket["plate_number"], "L 7777 ZZ")
        self.assertEqual(ticket["slot_code"], created.slot_code)

    def test_missing_ticket_view_returns_none(self):
        self.assertIsNone(self.service.get_ticket(9999))

    def test_capacity_limit(self):
        for i in range(12):
            self.service.vehicle_entry("Motor", f"L {1000+i} AA")
        with self.assertRaises(NoAvailableSlotError):
            self.service.vehicle_entry("Mobil", "L 9999 ZZ")


if __name__ == "__main__":
    unittest.main(verbosity=2)
