# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from fleet_pulse.fleet_pluse.doctype.transport_route.transport_route import get_route_suggestion


class FreightBooking(Document):
	def validate(self):
		if self.docstatus == 0:
			self.status = "Draft"
		if self.pickup_date and self.booking_date and getdate(self.pickup_date) < getdate(self.booking_date):
			frappe.throw(_("Pickup Date cannot be before Booking Date."))
		if flt(self.weight_ton) <= 0:
			frappe.throw(_("Weight must be greater than zero."))
		if self.route:
			self.set_freight_amount()

	def before_submit(self):
		self.status = "Confirmed"

	def before_cancel(self):
		linked = frappe.db.get_value("Trip Sheet", {"booking": self.name, "docstatus": ["<", 2]}, "name")
		if linked:
			frappe.throw(_("Cancel or delete Trip Sheet {0} before cancelling this booking.").format(linked))
		self.status = "Cancelled"

	def set_freight_amount(self):
		old = self.get_doc_before_save()
		# Reprice a draft when its inputs change, but never replace a negotiated amount.
		use_quote = not flt(self.freight_amount) or (
			old
			and old.freight_amount == old.suggested_freight == flt(self.freight_amount)
			and (old.route != self.route or old.weight_ton != flt(self.weight_ton))
		)
		self.update(get_route_suggestion(self.route, flt(self.weight_ton)))
		precision = self.precision("freight_amount")
		self.suggested_freight = flt(self.suggested_freight, precision)
		self.freight_amount = self.suggested_freight if use_quote else flt(self.freight_amount, precision)
		if self.freight_amount <= 0:
			frappe.throw(_("Freight Amount must be greater than zero."))
