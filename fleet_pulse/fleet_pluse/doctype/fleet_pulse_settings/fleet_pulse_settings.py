# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt
from frappe.model.document import Document


class FleetPulseSettings(Document):
	def validate(self):
		if not 0 <= flt(self.low_mileage_percent) <= 100:
			frappe.throw(_("Low Mileage Threshold must be between 0 and 100%."))
		if self.spare_issue_type and frappe.db.get_value("Stock Entry Type", self.spare_issue_type, "purpose") != "Material Issue":
			frappe.throw(_("Choose a Stock Entry Type with Material Issue purpose."))
		if self.transport_service_item:
			validate_service_item(self.transport_service_item)
		elif self.submit_invoice:
			frappe.throw(_("Select a Transport Service Item before enabling automatic submission."))


def validate_service_item(item_code):
	item = frappe.db.get_value("Item", item_code, ["disabled", "is_stock_item", "is_sales_item"], as_dict=True)
	if not item or item.disabled or item.is_stock_item or not item.is_sales_item:
		frappe.throw(_("Choose an enabled, non-stock sales item for freight in Fleet Pulse Settings."))
