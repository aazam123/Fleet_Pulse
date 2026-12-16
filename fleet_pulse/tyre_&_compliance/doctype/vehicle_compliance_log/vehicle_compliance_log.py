import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

EXPIRY_FIELDS = {"Insurance": "insurance_expiry", "PUC": "puc_expiry", "Fitness": "fitness_expiry", "Permit": "permit_expiry"}


class VehicleComplianceLog(Document):
	def validate(self):
		if getdate(self.valid_upto) < getdate(self.valid_from):
			frappe.throw(_("Valid Upto cannot precede Valid From."))
		if flt(self.renewal_cost) < 0:
			frappe.throw(_("Renewal Cost cannot be negative."))
		self.company = frappe.get_cached_value("Fleet Vehicle", self.vehicle, "company")
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		self.previous_expiry = None

	def before_submit(self):
		previous = self.get_doc_before_save()
		if not previous or previous.workflow_state != "Pending Approval" or self.workflow_state != "Approved":
			frappe.throw(_("Request approval and use the Approve action before submitting."))
		if "Fleet Manager" not in frappe.get_roles():
			frappe.throw(_("Only a Fleet Manager can approve this log."), frappe.PermissionError)
		if self.owner == frappe.session.user and frappe.session.user != "Administrator":
			frappe.throw(_("A different Fleet Manager must approve your request."))

	def on_submit(self):
		field = EXPIRY_FIELDS[self.document_type]
		previous = frappe.db.get_value("Fleet Vehicle", self.vehicle, field, for_update=True)
		if previous and getdate(self.valid_upto) < getdate(previous):
			frappe.throw(_("A renewal cannot shorten the vehicle's recorded validity."))
		self.db_set("previous_expiry", previous)
		frappe.db.set_value("Fleet Vehicle", self.vehicle, field, self.valid_upto)

	def before_cancel(self):
		stored = self.get_doc_before_save()
		self.vehicle, self.document_type = stored.vehicle, stored.document_type
		self.previous_expiry, self.valid_upto = stored.previous_expiry, stored.valid_upto
		field = EXPIRY_FIELDS[self.document_type]
		current = frappe.db.get_value("Fleet Vehicle", self.vehicle, field, for_update=True)
		latest = frappe.db.get_value("Vehicle Compliance Log", {"vehicle": self.vehicle, "document_type": self.document_type, "docstatus": 1}, "name", order_by="creation desc, name desc", for_update=True)
		if latest != self.name or getdate(current) != getdate(stored.valid_upto):
			frappe.throw(_("Cancel the latest renewal first. The expiry must still match this renewal."))

	def on_cancel(self):
		frappe.db.set_value("Fleet Vehicle", self.vehicle, EXPIRY_FIELDS[self.document_type], self.previous_expiry)
