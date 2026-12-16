# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class TransportRoute(Document):
	def before_naming(self):
		self.origin_city = (self.origin_city or "").strip()
		self.destination_city = (self.destination_city or "").strip()
		self.route_name = (self.route_name or "").strip()
		if not self.route_name and self.origin_city and self.destination_city:
			self.route_name = f"{self.origin_city} - {self.destination_city}"

	def validate(self):
		self.before_naming()
		if flt(self.standard_distance_km) <= 0:
			frappe.throw(_("Standard Distance must be greater than zero."))
		if flt(self.base_rate) <= 0:
			frappe.throw(_("Base Rate must be greater than zero."))


@frappe.whitelist()
def get_route_suggestion(route: str, weight_ton: float = 0):
	"""Quote the same route terms for Desk, imports and server-created bookings."""
	if not route:
		return {}
	doc = frappe.get_cached_doc("Transport Route", route)
	doc.check_permission("read")
	if doc.billing_basis == "Per Ton":
		units = flt(weight_ton)
	elif doc.billing_basis == "Per KM":
		units = doc.standard_distance_km
	elif doc.billing_basis == "Per Trip":
		units = 1
	else:
		frappe.throw(_("Unsupported billing basis on Transport Route {0}.").format(doc.name))
	return {
		"standard_distance_km": doc.standard_distance_km,
		"billing_basis": doc.billing_basis,
		"base_rate": doc.base_rate,
		"suggested_freight": units * doc.base_rate,
	}
