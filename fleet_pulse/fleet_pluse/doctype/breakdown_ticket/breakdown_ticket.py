# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from fleet_pulse.fleet_pluse.doctype.fleet_vehicle.fleet_vehicle import update_odometer


class BreakdownTicket(Document):
	def validate(self):
		vehicle = frappe.db.get_value(
			"Fleet Vehicle", self.vehicle, ["company", "current_odometer"], as_dict=True
		)
		if self.company and self.company != vehicle.company:
			frappe.throw(_("Vehicle and ticket companies must match"))
		self.company = vehicle.company
		self.odometer = flt(self.odometer) or vehicle.current_odometer
		if getdate(self.reported_on) > getdate():
			frappe.throw(_("Reported On cannot be in the future"))
		self.status = "Open"
		self.maintenance_log = None

	def before_submit(self):
		status = frappe.db.get_value("Fleet Vehicle", self.vehicle, "status", for_update=True)
		if status not in ("Available", "In Transit"):
			frappe.throw(_("Vehicle {0} is already under maintenance or inactive").format(self.vehicle))

	def on_submit(self):
		update_odometer(self.vehicle, self.odometer)
		frappe.db.set_value("Fleet Vehicle", self.vehicle, "status", "Under Maintenance")

	def before_cancel(self):
		previous = self.get_doc_before_save()
		if previous.maintenance_log:
			frappe.throw(_("Cancel the linked repair before cancelling this ticket"))
		self.vehicle = previous.vehicle
		self.status = "Cancelled"

	def on_cancel(self):
		self._release_vehicle()

	@frappe.whitelist()
	def start_repair(self):
		ticket = frappe.get_doc("Breakdown Ticket", self.name, for_update=True)
		ticket.check_permission("write")
		if ticket.docstatus != 1 or ticket.status != "Open":
			frappe.throw(_("Only an open, submitted breakdown can enter repair"))
		ticket.db_set("status", "Under Repair", notify=True)

	def resolve(self, log):
		self.db_set({"status": "Resolved", "maintenance_log": log}, notify=True)
		self._release_vehicle()

	def reopen(self):
		self.db_set({"status": "Open", "maintenance_log": None}, notify=True)
		frappe.db.set_value("Fleet Vehicle", self.vehicle, "status", "Under Maintenance")

	def _release_vehicle(self):
		status = frappe.db.get_value("Fleet Vehicle", self.vehicle, "status", for_update=True)
		if status != "Under Maintenance":
			return
		if frappe.db.get_value(
			"Breakdown Ticket",
			{"vehicle": self.vehicle, "docstatus": 1, "status": ["in", ["Open", "Under Repair"]]},
			for_update=True,
		):
			return
		trip = frappe.db.get_value(
			"Trip Sheet", {"vehicle": self.vehicle, "docstatus": 0, "status": "In Transit"}, for_update=True
		)
		frappe.db.set_value("Fleet Vehicle", self.vehicle, "status", "In Transit" if trip else "Available")
