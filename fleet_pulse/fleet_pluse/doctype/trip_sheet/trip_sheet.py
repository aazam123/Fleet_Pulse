import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, get_datetime, getdate, now_datetime

from fleet_pulse.fleet_pluse.doctype.fleet_pulse_settings.fleet_pulse_settings import validate_service_item
from fleet_pulse.fleet_pluse.doctype.fleet_vehicle.fleet_vehicle import update_odometer
from fleet_pulse.utils import expiry_fields, setting


class TripSheet(Document):
	def validate(self):
		self.status = self.workflow_state or self.meta.get_field("status").default
		self.pod_attached = bool(self.pod_document)
		previous = self.get_doc_before_save()
		if self.sales_invoice:
			frappe.throw(_("Invoices are created only after proof of delivery."))
		if previous and previous.status == "In Transit":
			for field in ("driver", "vehicle", "booking", "dispatch_datetime", "start_odometer", "scheduled_departure", "scheduled_arrival"):
				if self.has_value_changed(field):
					frappe.throw(_("Cannot change {0} after dispatch.").format(self.meta.get_label(field)))
		elif self.status == "In Transit":
			self.dispatch_datetime = now_datetime()
		else:
			self.dispatch_datetime = None
		self.arrival_datetime = now_datetime() if self.docstatus == 1 else None
		def checkpoints(doc):
			return [(row.latitude, row.longitude, str(row.recorded_at)) for row in doc.locations]
		if checkpoints(self) != (checkpoints(previous) if previous else []):
			if not self.flags.recording_location:
				frappe.throw(_("Use Record Location for check-ins."))
		self.validate_booking()
		self.validate_schedule()
		self.validate_resources()
		self.calculate_totals()

	def validate_booking(self):
		booking = frappe.db.get_value(
			"Freight Booking", self.booking,
			["docstatus", "company", "customer", "route", "freight_amount", "weight_ton", "cargo_description"],
			as_dict=True, for_update=True,
		)
		if not booking or booking.docstatus != 1:
			frappe.throw(_("Select a confirmed Freight Booking."))
		if frappe.db.get_value(
			"Trip Sheet", {"booking": self.booking, "name": ["!=", self.name], "docstatus": ["<", 2]},
			"name", for_update=True,
		):
			frappe.throw(_("Booking {0} already has a trip.").format(self.booking))
		for field in ("company", "customer", "route", "freight_amount", "weight_ton", "cargo_description"):
			self.set(field, booking[field])
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		if not self.stops:
			origin, destination = frappe.db.get_value("Transport Route", self.route, ["origin_city", "destination_city"])
			self.append("stops", {"stop_type": "Pickup", "location": origin})
			self.append("stops", {"stop_type": "Drop", "location": destination})

	def validate_schedule(self):
		if not self.scheduled_departure or not self.scheduled_arrival:
			frappe.throw(_("Enter the scheduled departure and expected arrival."))
		start, end = get_datetime(self.scheduled_departure), get_datetime(self.scheduled_arrival)
		if end <= start:
			frappe.throw(_("Expected arrival must follow scheduled departure."))
		if self.stops[0].stop_type != "Pickup" or self.stops[-1].stop_type != "Drop":
			frappe.throw(_("Start with a pickup and finish with a drop."))
		if self.has_value_changed("workflow_state") and self.status == "In Transit":
			self.stops[0].reached_at = self.dispatch_datetime
		if self.arrival_datetime and not self.stops[-1].reached_at:
			self.stops[-1].reached_at = self.arrival_datetime
		last = get_datetime(self.dispatch_datetime) if self.dispatch_datetime else None
		for stop in self.stops:
			if stop.planned_at:
				if not start <= get_datetime(stop.planned_at) <= end:
					frappe.throw(_("Stop {0} is outside the schedule or out of order.").format(stop.idx))
				start = get_datetime(stop.planned_at)
			if stop.reached_at:
				if not last or not last <= get_datetime(stop.reached_at) <= now_datetime():
					frappe.throw(_("Check actual arrival at stop {0}.").format(stop.idx))
				last = get_datetime(stop.reached_at)

	def validate_resources(self):
		fields = expiry_fields()
		vehicle = frappe.db.get_value(
			"Fleet Vehicle", self.vehicle, ["company", "status", "current_odometer", "capacity_ton", *fields],
			as_dict=True, for_update=True,
		)
		driver = frappe.db.get_value("Employee", self.driver, ["company", "status"], as_dict=True, for_update=True)
		if not vehicle or not driver or vehicle.company != self.company or driver.company != self.company:
			frappe.throw(_("Select a vehicle and driver from the booking company."))
		if driver.status != "Active" or vehicle.status == "Inactive":
			frappe.throw(_("The driver and vehicle must be active."))
		if self.weight_ton > vehicle.capacity_ton:
			frappe.throw(_("The booked load exceeds vehicle capacity."))
		if self.docstatus == 1:
			if vehicle.status != "In Transit" or flt(self.end_odometer) < vehicle.current_odometer:
				frappe.throw(_("Delivery requires an in-transit vehicle and its latest odometer reading."))
			return
		dispatching = self.status == "In Transit" and self.has_value_changed("workflow_state")
		if dispatching:
			if vehicle.status != "Available" or flt(self.start_odometer) < vehicle.current_odometer:
				frappe.throw(_("Dispatch requires an available vehicle and its latest odometer reading."))
			expired = [
				label for field, label in fields.items()
				if vehicle[field] and getdate(vehicle[field]) < getdate()
			]
			if expired:
				frappe.throw(_("Dispatch blocked. Expired: {0}.").format(", ".join(expired)))
		for field in ("vehicle", "driver"):
			filters = {"name": ["!=", self.name], field: self.get(field), "docstatus": 0}
			active = frappe.db.get_value("Trip Sheet", {**filters, "status": "In Transit"}, "name", for_update=True)
			if active and self.status == "In Transit":
				frappe.throw(_("{0} is on active trip {1}.").format(self.get(field), active))
			filters.update({
				"status": ["in", ["Scheduled", "In Transit"]],
				"scheduled_departure": ["<", self.scheduled_arrival],
				"scheduled_arrival": [">", self.scheduled_departure],
			})
			conflict = frappe.db.get_value("Trip Sheet", filters, "name", for_update=True)
			if conflict:
				frappe.throw(_("{0} is already scheduled on trip {1}.").format(self.get(field), conflict))

	def calculate_totals(self):
		self.distance_km = flt(self.end_odometer) - flt(self.start_odometer) if self.end_odometer else 0
		if flt(self.start_odometer) < 0 or self.distance_km < 0:
			frappe.throw(_("Check start and end odometer readings."))
		if self.end_odometer:
			latest = frappe.db.get_value(
				"Fuel Log", {"trip_sheet": self.name, "docstatus": 1}, ["odometer_reading", "posting_date"],
				order_by="odometer_reading desc, posting_date desc", as_dict=True, for_update=True,
			)
			if latest and (latest.odometer_reading > flt(self.end_odometer) or latest.posting_date > getdate(self.arrival_datetime)):
				frappe.throw(_("The trip must cover its submitted fuel readings."))
		if any(flt(row.amount) <= 0 for row in self.expenses):
			frappe.throw(_("Expense amounts must be positive."))
		self.total_expense = sum(flt(row.amount, row.precision("amount")) for row in self.expenses)
		self.net_trip_margin = self.freight_amount - self.total_expense

	def on_update(self):
		if self.status == "In Transit" and self.has_value_changed("workflow_state"):
			update_odometer(self.vehicle, self.start_odometer)
			self.set_vehicle_state("In Transit", self.stops[0].location, self.dispatch_datetime)
		previous = self.get_doc_before_save()
		if previous and previous.booking != self.booking:
			frappe.db.set_value("Freight Booking", previous.booking, "status", "Confirmed")
		if self.is_new() or self.has_value_changed("booking") or self.has_value_changed("workflow_state"):
			frappe.db.set_value("Freight Booking", self.booking, "status", "Trip Assigned")

	def set_vehicle_state(self, status, location, timestamp):
		frappe.db.set_value("Fleet Vehicle", self.vehicle, {
			"status": status, "last_location": location, "location_updated_at": timestamp,
		})

	def before_submit(self):
		if self.status != "Delivered" or self.get_doc_before_save().status != "In Transit" or not self.end_odometer:
			frappe.throw(_("Enter the end odometer and mark the in-transit trip Delivered."))

	def on_submit(self):
		update_odometer(self.vehicle, self.end_odometer)
		self.set_vehicle_state("Available", self.stops[-1].location, self.arrival_datetime)

	def before_update_after_submit(self):
		previous = self.get_doc_before_save()
		if not self.is_child_table_same("expenses"):
			frappe.throw(_("Trip expenses are frozen at delivery."))
		if previous.status == "POD Received" and previous.pod_document != self.pod_document:
			frappe.throw(_("Proof of delivery cannot be replaced after acknowledgement."))
		self.status = self.workflow_state
		self.pod_attached = bool(self.pod_document)
		if self.status == "POD Received" and not self.sales_invoice:
			if not self.pod_document or not frappe.db.exists("File", {
				"attached_to_doctype": self.doctype, "attached_to_name": self.name, "file_url": self.pod_document,
			}):
				frappe.throw(_("Attach the signed POD file to this trip before acknowledging it."))
			if not cint(setting("batch_freight_billing")) and not setting("transport_service_item"):
				frappe.throw(_("Set the Transport Service Item in Fleet Pulse Settings before receiving POD."))

	def on_update_after_submit(self):
		if self.status != "POD Received" or self.sales_invoice or cint(setting("batch_freight_billing")):
			return
		item_code = setting("transport_service_item")
		validate_service_item(item_code)
		invoice = frappe.new_doc("Sales Invoice")
		invoice.update({
			"customer": self.customer, "company": self.company, "currency": self.currency,
			"remarks": _("Freight for LR {0} / Booking {1}").format(self.lr_number, self.booking),
		})
		invoice.append("items", {"item_code": item_code, "qty": 1, "rate": self.freight_amount})
		invoice.set_missing_values()
		invoice.insert()
		if cint(setting("submit_invoice")):
			invoice.submit()
		self.db_set("sales_invoice", invoice.name)
		self.db_set("billing_status", "Invoiced")
		frappe.db.set_value("Freight Booking", self.booking, "status", "Invoiced")

	def before_cancel(self):
		from fleet_pulse.driver_settlement.doctype.driver_settlement.driver_settlement import validate_trip_cancellation

		frappe.db.get_value("Trip Sheet", self.name, "name", for_update=True)
		validate_trip_cancellation(self.name)
		if frappe.db.exists("Freight Billing Item", {"trip_sheet": self.name, "docstatus": 1}):
			frappe.throw(_("Cancel the Freight Billing Batch before cancelling this trip."))
		previous = self.get_doc_before_save()
		self.booking, self.sales_invoice = previous.booking, previous.sales_invoice
		if self.sales_invoice:
			state = frappe.db.get_value("Sales Invoice", self.sales_invoice, "docstatus", for_update=True)
			if state == 1:
				frappe.throw(_("Cancel Sales Invoice {0} before cancelling this trip.").format(self.sales_invoice))
			if state == 0:
				frappe.msgprint(_("Review unposted draft Sales Invoice {0}; it has not been deleted.").format(self.sales_invoice), indicator="orange")
		self.status = self.workflow_state = "Cancelled"

	def on_cancel(self):
		# Delivery already released the vehicle. A newer trip may now own it.
		frappe.db.set_value("Freight Booking", self.booking, "status", "Confirmed")

	def on_trash(self):
		if not self.docstatus:
			if self.status == "In Transit":
				frappe.throw(_("An in-transit trip cannot be deleted."))
			self.on_cancel()


@frappe.whitelist()
def get_events(start, end, filters=None, **kwargs):
	filters = frappe.parse_json(filters) or []
	if isinstance(filters, dict):
		filters = [[key, "=", value] for key, value in filters.items()]
	filters += [
		["Trip Sheet", "scheduled_departure", "<", end],
		["Trip Sheet", "scheduled_arrival", ">", start],
		["Trip Sheet", "docstatus", "<", 2],
	]
	return frappe.get_list(
		"Trip Sheet", filters=filters,
		fields=["name", "vehicle", "scheduled_departure", "scheduled_arrival", "docstatus"],
		limit_page_length=0,
	)


@frappe.whitelist(methods=["POST"])
def record_location(name: str, latitude: float, longitude: float):
	trip = frappe.get_doc("Trip Sheet", name, for_update=True)
	trip.check_permission("write")
	if trip.status != "In Transit":
		frappe.throw(_("Location can be recorded only while the trip is In Transit."))
	if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
		frappe.throw(_("Enter a valid latitude and longitude."))
	recorded = now_datetime()
	trip.append("locations", {"latitude": latitude, "longitude": longitude, "recorded_at": recorded})
	trip.flags.recording_location = True
	trip.save()
	frappe.db.set_value("Fleet Vehicle", trip.vehicle, {
		"last_location": f"{latitude:.6f}, {longitude:.6f}", "location_updated_at": recorded,
	})
	return trip.locations[-1].name
