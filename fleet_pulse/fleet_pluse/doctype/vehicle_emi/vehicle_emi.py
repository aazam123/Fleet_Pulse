# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class VehicleEMI(Document):
	def validate(self):
		self.set_company()
		self.amount = flt(self.amount, self.precision("amount"))
		if self.amount <= 0:
			frappe.throw(_("Amount must be greater than zero"))

	def set_company(self):
		"""Keep the installment in the vehicle's company; Company supplies its currency."""
		if not self.vehicle:
			return
		company = frappe.db.get_value("Fleet Vehicle", self.vehicle, "company")
		if not company:
			frappe.throw(_("Set Company on Fleet Vehicle {0} before recording an installment").format(self.vehicle))
		if self.company and self.company != company:
			frappe.throw(
				_("Company must be {0}, the company of Fleet Vehicle {1}").format(company, self.vehicle)
			)
		self.company = company
