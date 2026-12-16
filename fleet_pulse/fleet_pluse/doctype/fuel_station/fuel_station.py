# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class FuelStation(Document):
	def validate(self):
		if self.supplier and frappe.db.get_value("Supplier", self.supplier, "disabled"):
			frappe.throw(_("Choose an active Supplier for this fuel station."))
