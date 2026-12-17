"""Flask web interface for the Smart Parking PBO project."""
from flask import Flask, abort, flash, redirect, render_template, request, url_for
from parking_core import ParkingService, ParkingError

app = Flask(__name__)
app.config["SECRET_KEY"] = "smart-parking-demo-change-this-key"
service = ParkingService()


@app.get("/")
def index():
    data = service.dashboard_data()
    return render_template("index.html", **data)


@app.post("/entry")
def entry():
    vehicle_type = request.form.get("vehicle_type", "")
    plate_number = request.form.get("plate_number", "")
    try:
        ticket = service.vehicle_entry(vehicle_type, plate_number)
        flash(
            f"Kendaraan {ticket.plate_number} berhasil masuk. Tiket elektronik dibuat.",
            "success",
        )
        # Show the new e-ticket immediately so it can be printed or saved as PDF.
        return redirect(url_for("ticket_detail", ticket_id=ticket.ticket_id))
    except ParkingError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))


@app.get("/ticket/<int:ticket_id>")
def ticket_detail(ticket_id: int):
    try:
        ticket = service.get_ticket(ticket_id)
    except ParkingError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    if ticket is None:
        abort(404)
    return render_template("ticket.html", ticket=ticket)


@app.post("/checkout/<int:ticket_id>")
def checkout(ticket_id: int):
    try:
        service.vehicle_exit(ticket_id)
        flash("Checkout berhasil. Bukti pembayaran parkir sudah diperbarui.", "success")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))
    except ParkingError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
