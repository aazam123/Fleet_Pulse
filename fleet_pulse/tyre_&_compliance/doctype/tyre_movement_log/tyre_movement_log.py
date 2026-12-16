import json

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from fleet_pulse.fleet_pluse.doctype.fleet_vehicle.fleet_vehicle import update_odometer

STATE_FIELDS = ("status", "current_vehicle", "axle_position", "mounted_on", "retread_count", "last_retread_on", "km_since_retread")


def snapshot(tyre):
	return {field: str(tyre.get(field)) if field in ("mounted_on", "last_retread_on") and tyre.get(field) else tyre.get(field) for field in STATE_FIELDS}


class TyreMovementLog(Document):
	def validate(self):
		self.axle_position = (self.axle_position or "").strip().upper()
		if self.action == "Mount" and not self.axle_position:
			frappe.throw(_("Axle Position is required for mounting."))
		if flt(self.odometer_reading) < 0 or getdate(self.posting_date) > getdate():
			frappe.throw(_("Check the odometer and posting date; future movements are not allowed."))
		self.company = frappe.get_cached_value("Fleet Vehicle", self.vehicle, "company")
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		self.previous_state = self.applied_state = None

	def before_submit(self):
		previous = self.get_doc_before_save()
		if not previous or previous.workflow_state != "Pending Approval" or self.workflow_state != "Approved":
			frappe.throw(_("Request approval and use the Approve action before submitting."))
		if "Fleet Manager" not in frappe.get_roles():
			frappe.throw(_("Only a Fleet Manager can approve this log."), frappe.PermissionError)
		if self.owner == frappe.session.user and frappe.session.user != "Administrator":
			frappe.throw(_("A different Fleet Manager must approve your request."))

	def on_submit(self):
		current = frappe.db.get_value("Fleet Vehicle", self.vehicle, "current_odometer", for_update=True)
		tyre = frappe.get_doc("Tyre Asset", self.tyre, for_update=True)
		latest = frappe.db.get_value("Tyre Movement Log", {"tyre": self.tyre, "docstatus": 1, "name": ["!=", self.name]}, "posting_date", order_by="posting_date desc, creation desc", for_update=True)
		if latest and getdate(self.posting_date) < getdate(latest):
			frappe.throw(_("Movement cannot precede the latest submitted tyre movement."))
		if flt(self.odometer_reading) < flt(current):
			frappe.throw(_("Movement odometer cannot be below the current vehicle reading."))
		if tyre.status == "Scrapped":
			frappe.throw(_("Scrapped tyres cannot be moved."))
		if self.action == "Mount":
			if tyre.status not in ("In Stock", "Retreading"):
				frappe.throw(_("Remove a mounted tyre before mounting it elsewhere."))
		else:
			if tyre.status != "Mounted" or tyre.current_vehicle != self.vehicle:
				frappe.throw(_("The tyre must be mounted on the selected vehicle before removal or scrap."))
		# Account for distance on the old set of tyres before changing the mount.
		update_odometer(self.vehicle, self.odometer_reading)
		tyre.reload()
		before = snapshot(tyre)
		if self.action == "Mount":
			tyre.status, tyre.current_vehicle, tyre.axle_position = "Mounted", self.vehicle, self.axle_position
		else:
			tyre.status = "Retreading" if self.action == "Remove / Retread" else "Scrapped"
		tyre.save(ignore_permissions=True)
		self.db_set({"previous_state": json.dumps(before, default=str), "applied_state": json.dumps(snapshot(tyre), default=str)})

	def before_cancel(self):
		stored = self.get_doc_before_save()
		self.tyre, self.vehicle = stored.tyre, stored.vehicle
		self.previous_state, self.applied_state = stored.previous_state, stored.applied_state
		current = frappe.db.get_value("Fleet Vehicle", self.vehicle, "current_odometer", for_update=True)
		tyre = frappe.get_doc("Tyre Asset", self.tyre, for_update=True)
		latest = frappe.db.get_value("Tyre Movement Log", {"tyre": self.tyre, "docstatus": 1}, "name", order_by="creation desc, name desc", for_update=True)
		if latest != self.name or flt(current) != flt(stored.odometer_reading) or snapshot(tyre) != json.loads(stored.applied_state):
			frappe.throw(_("Cancel later tyre movements first. Cancellation is blocked after further mileage or direct tyre changes."))
		before = json.loads(stored.previous_state)
		if before["status"] == "Mounted":
			occupied = frappe.db.exists("Tyre Asset", {"current_vehicle": before["current_vehicle"], "axle_position": before["axle_position"], "status": "Mounted", "name": ["!=", self.tyre]})
			if occupied:
				frappe.throw(_("The previous axle position is occupied; remove its tyre first."))

	def on_cancel(self):
		# Restore mount metadata, never rewind physical odometers or lifetime kilometres.
		frappe.db.set_value("Tyre Asset", self.tyre, json.loads(self.previous_state))
