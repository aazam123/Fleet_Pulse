import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import escape_html, flt, getdate

from fleet_pulse.fleet_pluse.doctype.fleet_vehicle.fleet_vehicle import update_odometer
from fleet_pulse.utils import get_alert_recipients, setting


class FuelLog(Document):
	def validate(self):
		if not self.vehicle or not self.fuel_station:
			frappe.throw(_("Vehicle and Fuel Station are required."))
		if getdate(self.posting_date) > getdate():
			frappe.throw(_("Fuel cannot be posted in the future."))
		self.supplier = frappe.db.get_value("Fuel Station", self.fuel_station, "supplier")
		if not self.supplier or frappe.db.get_value("Supplier", self.supplier, "disabled"):
			frappe.throw(_("Choose a Fuel Station with an active Supplier."))
		completed_trip = self.validate_trip()
		# Serialize submissions and cancellations for this vehicle before reading its fuel history.
		vehicle = frappe.db.get_value(
			"Fleet Vehicle",
			self.vehicle,
			["company", "current_odometer", "standard_mileage"],
			as_dict=True,
			for_update=self.docstatus == 1,
		)
		if self.company and self.company != vehicle.company:
			frappe.throw(_("Company must match the vehicle's company."))
		self.company = vehicle.company
		self.standard_mileage = flt(vehicle.standard_mileage)
		self.calculate_total_amount()
		current = flt(vehicle.current_odometer)
		if not completed_trip and flt(self.odometer_reading) < current:
			frappe.throw(_("Odometer Reading cannot be below the current vehicle reading ({0}).").format(current))
		self.flags.advance_odometer = flt(self.odometer_reading) > current
		self.calculate_mileage()

	def on_submit(self):
		if self.flags.advance_odometer:
			update_odometer(self.vehicle, flt(self.odometer_reading))
		self.alert_low_mileage()

	def before_cancel(self):
		frappe.db.get_value("Fleet Vehicle", self.vehicle, "name", for_update=True)
		latest = self.latest_fill()
		if latest.name != self.name:
			frappe.throw(_("Cancel newer Fuel Log {0} first to preserve the mileage history.").format(latest.name))
		# The physical odometer and tyre readings cannot be rolled back by cancelling a purchase.

	def validate_trip(self):
		if not self.trip_sheet:
			return False
		reading = flt(self.odometer_reading)
		trip = frappe.db.get_value(
			"Trip Sheet",
			self.trip_sheet,
			[
				"docstatus", "status", "vehicle", "company", "dispatch_datetime", "arrival_datetime",
				"start_odometer", "end_odometer",
			],
			as_dict=True,
			for_update=self.docstatus == 1,
		)
		dispatched = trip.docstatus == 0 and trip.status == "In Transit"
		completed = trip.docstatus == 1 and trip.status in ("Delivered", "POD Received")
		if not dispatched and not completed:
			frappe.throw(_("Fuel may only be logged against a dispatched or delivered trip."))
		if trip.vehicle != self.vehicle or (self.company and self.company != trip.company):
			frappe.throw(_("Trip Sheet must match the vehicle and company."))
		self.company = trip.company
		date = getdate(self.posting_date)
		if date < getdate(trip.dispatch_datetime) or (completed and date > getdate(trip.arrival_datetime)):
			frappe.throw(_("Posting Date must be within the trip dates."))
		if reading < flt(trip.start_odometer) or (completed and reading > flt(trip.end_odometer)):
			frappe.throw(_("Odometer Reading must be within the trip readings."))
		# A completed trip has already advanced the vehicle to its end reading.
		return completed

	def calculate_total_amount(self):
		if flt(self.liters) <= 0:
			frappe.throw(_("Fuel Liters must be greater than 0."))
		if flt(self.rate_per_liter) <= 0:
			frappe.throw(_("Rate per Liter must be greater than 0."))

		self.total_amount = flt(flt(self.liters) * flt(self.rate_per_liter), self.precision("total_amount"))

	def latest_fill(self):
		# New submits have not been written yet. modified orders equal-day, equal-reading submits.
		return frappe.db.get_value(
			"Fuel Log",
			{"vehicle": self.vehicle, "docstatus": 1},
			["name", "posting_date", "odometer_reading"],
			order_by="posting_date desc, odometer_reading desc, modified desc, name desc",
			as_dict=True,
			for_update=self.docstatus != 0,
		)

	def calculate_mileage(self):
		previous = self.latest_fill()
		self.has_previous_reading = int(bool(previous))
		self.distance_km = self.calculated_kmpl = self.mileage_variance_percent = 0
		if not previous:
			return
		if getdate(self.posting_date) < getdate(previous.posting_date):
			frappe.throw(_("Posting Date cannot precede submitted Fuel Log {0}.").format(previous.name))
		distance = flt(self.odometer_reading) - flt(previous.odometer_reading)
		if distance < 0:
			frappe.throw(_("Odometer Reading cannot be below Fuel Log {0} ({1}).").format(
				previous.name, previous.odometer_reading
			))
		actual = distance / flt(self.liters)
		self.distance_km = flt(distance, self.precision("distance_km"))
		self.calculated_kmpl = flt(actual, self.precision("calculated_kmpl"))
		if self.standard_mileage > 0:
			self.mileage_variance_percent = flt(
				(actual - self.standard_mileage) * 100 / self.standard_mileage,
				self.precision("mileage_variance_percent"),
			)

	def alert_low_mileage(self):
		if not self.has_previous_reading or self.standard_mileage <= 0:
			return
		threshold = flt(setting("low_mileage_percent"))
		if threshold <= 0 or self.mileage_variance_percent >= -threshold:
			return
		message = _("Low mileage for {0}: {1} KMPL, {2}% below the standard of {3} KMPL.").format(
			escape_html(self.vehicle), self.calculated_kmpl, -self.mileage_variance_percent, self.standard_mileage
		)
		for user in get_alert_recipients():
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"type": "Alert",
					"for_user": user,
					"from_user": frappe.session.user,
					"subject": message,
					"document_type": self.doctype,
					"document_name": self.name,
				}
			).insert(ignore_permissions=True)