from app import db
from datetime import datetime

class Instrument(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(100))
    status = db.Column(db.String(30), default="Available")

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    instrument_id = db.Column(db.Integer, db.ForeignKey("instrument.id"), nullable=False)
    researcher = db.Column(db.String(120), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(30), default="Booked")

class UsageLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("booking.id"))
    instrument_id = db.Column(db.Integer, db.ForeignKey("instrument.id"), nullable=False)
    actual_start = db.Column(db.DateTime, nullable=False)
    actual_end = db.Column(db.DateTime)

class MaintenanceEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    instrument_id = db.Column(db.Integer, db.ForeignKey("instrument.id"), nullable=False)
    description = db.Column(db.String(250))
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime)
    event_type = db.Column(db.String(30), default="Maintenance")