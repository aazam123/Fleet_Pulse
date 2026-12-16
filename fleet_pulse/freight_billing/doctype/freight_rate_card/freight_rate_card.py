import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate


class FreightRateCard(Document):
	def validate(self):
		if flt(self.rate) <= 0:
			frappe.throw(_("Rate must be positive."))
		if self.valid_to and getdate(self.valid_to) < getdate(self.valid_from):
			frappe.throw(_("Valid To cannot be earlier than Valid From."))
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		# Serialize overlapping rate edits for the same customer.
		frappe.db.get_value("Customer", self.customer, "name", for_update=True)
		if self.is_active:
			rows = frappe.get_all("Freight Rate Card", filters={"company": self.company, "customer": self.customer,
				"route": self.route, "vehicle_type": self.vehicle_type, "is_active": 1, "name": ["!=", self.name]},
				fields=["valid_from", "valid_to"])
			for row in rows:
				if (not self.valid_to or getdate(row.valid_from) <= getdate(self.valid_to)) and (not row.valid_to or getdate(self.valid_from) <= getdate(row.valid_to)):
					frappe.throw(_("An active rate card already covers these dates for this customer, route and vehicle type."))
