# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, today

from importlib import import_module

add_distance = import_module("fleet_pulse.tyre_&_compliance.doctype.tyre_asset.tyre_asset").add_distance


class FleetVehicle(Document):
	def before_naming(self):
		self.vehicle_no = (self.vehicle_no or "").strip().upper()

	def validate(self):
		if flt(self.capacity_ton) <= 0 or flt(self.standard_mileage) <= 0:
			frappe.throw(_("Capacity and Standard Mileage must be greater than zero"))
		if self.assigned_driver:
			employee = frappe.db.get_value("Employee", self.assigned_driver, ["company", "status"], as_dict=True)
			if employee.company != self.company or employee.status != "Active":
				frappe.throw(_("Assigned Driver must be an active employee of this company"))
		previous = self.get_doc_before_save()
		if not previous:
			self.current_odometer = flt(self.opening_odometer) or flt(self.current_odometer)
			self.opening_odometer = self.current_odometer
		elif flt(self.current_odometer) != flt(previous.current_odometer):
			frappe.throw(_("Current Odometer is updated only from vehicle readings"))
		if not previous or previous.status != self.status:
			if self.status == "In Transit" or (previous and previous.status == "In Transit"):
				frappe.throw(_("Use Trip Sheet to change the In Transit status"))
			if previous and frappe.db.exists(
				"Breakdown Ticket", {"vehicle": self.name, "docstatus": 1, "status": ["in", ["Open", "Under Repair"]]}
			):
				frappe.throw(_("Resolve the breakdown before changing vehicle status"))
		self.last_location = previous.last_location if previous else None
		self.location_updated_at = previous.location_updated_at if previous else None


def update_odometer(vehicle, reading):
	"""Apply only new kilometres. Overlapping logs and resubmissions never rewind the clock."""
	precision = frappe.get_precision("Fleet Vehicle", "current_odometer")
	reading = flt(reading, precision)
	current = frappe.db.get_value("Fleet Vehicle", vehicle, "current_odometer", for_update=True)
	delta = flt(reading - flt(current), precision)
	if delta <= 0:
		return 0
	frappe.db.set_value("Fleet Vehicle", vehicle, "current_odometer", reading)
	add_distance(vehicle, delta)
	return delta




def alert_user(doctype, name, description, user, urgent):
	"""One open task per recipient and due point. Escalate the existing task when due."""
	filters = {
		"reference_type": doctype,
		"reference_name": name,
		"description": description,
		"allocated_to": user,
		"status": "Open",
	}
	task = frappe.db.get_value("ToDo", filters, ["name", "priority"], as_dict=True)
	priority = "High" if urgent else "Medium"
	if not task:
		frappe.get_doc({"doctype": "ToDo", **filters, "date": today(), "priority": priority}).insert(
			ignore_permissions=True
		)
	elif task.priority != priority:
		frappe.db.set_value("ToDo", task.name, "priority", priority)
	else:
		return False
	return True
