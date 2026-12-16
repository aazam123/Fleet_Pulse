# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.query_builder.functions import IfNull
from frappe.utils import cint, flt, now, today


class TyreAsset(Document):
	def before_naming(self):
		self.tyre_serial_no = (self.tyre_serial_no or "").strip().upper()

	def validate(self):
		previous = self.get_doc_before_save()
		if previous and previous.status == "Scrapped" and self.status != "Scrapped":
			frappe.throw(_("A scrapped tyre cannot return to service"))
		if previous:
			self.total_km_run = previous.total_km_run
			self.km_since_retread = previous.km_since_retread
			self.retread_count = previous.retread_count
			self.last_retread_on = previous.last_retread_on
		else:
			self.km_since_retread = flt(self.total_km_run)
			self.retread_count = 0
			self.last_retread_on = None

		if self.status == "In Stock" and self.current_vehicle and (not previous or previous.status != "Mounted"):
			self.status = "Mounted"
		if previous and previous.status == "Retreading" and self.status in ("In Stock", "Mounted"):
			self.retread_count = cint(previous.retread_count) + 1
			self.last_retread_on = today()
			self.km_since_retread = 0

		if self.status != "Mounted":
			self.current_vehicle = None
			self.axle_position = None
			self.mounted_on = None
			return

		self.axle_position = (self.axle_position or "").strip().upper()
		if not self.current_vehicle or not self.axle_position:
			frappe.throw(_("A mounted tyre requires a vehicle and an axle position"))
		if previous and (self.current_vehicle, self.axle_position) == (
			previous.current_vehicle,
			previous.axle_position,
		):
			self.mounted_on = previous.mounted_on
			return

		# Serialize competing mounts and odometer changes for this vehicle.
		status = frappe.db.get_value("Fleet Vehicle", self.current_vehicle, "status", for_update=True)
		if status == "Inactive":
			frappe.throw(_("Cannot mount tyres on an inactive vehicle"))
		occupant = frappe.db.get_value(
			"Tyre Asset",
			{
				"current_vehicle": self.current_vehicle,
				"axle_position": self.axle_position,
				"status": "Mounted",
				"name": ["!=", self.name],
			},
			for_update=True,
		)
		if occupant:
			frappe.throw(_("Position {0} already has tyre {1}").format(self.axle_position, occupant))
		self.mounted_on = today()


@frappe.whitelist()
def mount_tyre(tyre: str, vehicle: str, axle_position: str):
	"""Mount a stock or returned tyre. Distance already on the clock is kept."""
	doc = frappe.get_doc("Tyre Asset", tyre)
	if doc.status not in ("In Stock", "Retreading"):
		frappe.throw(_("{0} cannot be mounted while it is {1}").format(tyre, doc.status))
	doc.status = "Mounted"
	doc.current_vehicle = vehicle
	doc.axle_position = axle_position
	doc.save()
	return doc.name


@frappe.whitelist()
def send_for_retread(tyre: str):
	doc = frappe.get_doc("Tyre Asset", tyre)
	if doc.status == "Scrapped":
		frappe.throw(_("{0} is scrapped and cannot be retreaded").format(tyre))
	doc.status = "Retreading"
	doc.current_vehicle = None
	doc.axle_position = None
	doc.save()
	return doc.name


def add_distance(vehicle, distance):
	"""Add kilometres already proven new, once, to every tyre mounted on the vehicle."""
	tyre = frappe.qb.DocType("Tyre Asset")
	(
		frappe.qb.update(tyre)
		.set(tyre.total_km_run, IfNull(tyre.total_km_run, 0) + distance)
		.set(tyre.km_since_retread, IfNull(tyre.km_since_retread, 0) + distance)
		.set(tyre.modified, now())
		.set(tyre.modified_by, frappe.session.user)
		.where((tyre.current_vehicle == vehicle) & (tyre.status == "Mounted"))
	).run()
	frappe.clear_document_cache("Tyre Asset")
