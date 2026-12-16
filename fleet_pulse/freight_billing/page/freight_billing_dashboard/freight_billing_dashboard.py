import frappe
from frappe import _
from frappe.utils import flt, today

from fleet_pulse.utils import setting


@frappe.whitelist()
def get_dashboard(company=None):
	if not frappe.has_permission("Freight Billing Batch", "read"):
		frappe.throw(_("Not permitted to read Freight Billing."), frappe.PermissionError)
	companies = frappe.get_list("Company", pluck="name", order_by="name", limit_page_length=0)
	company = company or frappe.defaults.get_user_default("Company")
	if company and company not in companies:
		frappe.throw(_("Company is not accessible."), frappe.PermissionError)
	company = company or (companies[0] if companies else None)
	if not company:
		frappe.throw(_("No accessible Company found."))
	filters = {"company": company}
	batches = frappe.get_list("Freight Billing Batch", filters=filters,
		fields=["docstatus", "count(name) as count", "sum(total_billing_amount) as amount", "sum(total_trips) as trips"],
		group_by="docstatus", limit_page_length=0)
	counts = {str(row.docstatus): row.count for row in batches}
	submitted = next((row for row in batches if row.docstatus == 1), None)
	drafts = next((row for row in batches if row.docstatus == 0), None)
	recent = frappe.get_list("Freight Billing Batch", filters=filters,
		fields=["name", "customer", "posting_date", "docstatus", "total_trips", "total_billing_amount", "sales_invoice"],
		order_by="modified desc", limit_page_length=8)
	ready = None
	if frappe.has_permission("Trip Sheet", "read"):
		candidates = frappe.get_list("Trip Sheet", filters={"company": company, "docstatus": 1,
			"pod_attached": 1, "pod_document": ["is", "set"], "sales_invoice": ["is", "not set"]},
			fields=["name", "lr_number", "customer", "arrival_datetime", "pod_document"], order_by="arrival_datetime asc", limit_page_length=0)
		attached = {(row.attached_to_name, row.file_url) for row in frappe.get_all("File", filters={"attached_to_doctype": "Trip Sheet",
			"attached_to_name": ["in", [row.name for row in candidates]]}, fields=["attached_to_name", "file_url"])} if candidates else set()
		batched = set(frappe.get_all("Freight Billing Item", filters={"docstatus": 1,
			"trip_sheet": ["in", [row.name for row in candidates]]}, pluck="trip_sheet")) if candidates else set()
		ready = [row for row in candidates if (row.name, row.pod_document) in attached and row.name not in batched]
	rate_count = None
	if frappe.has_permission("Freight Rate Card", "read"):
		rates = frappe.get_list("Freight Rate Card", filters={"company": company, "is_active": 1,
			"valid_from": ["<=", today()]}, fields=["valid_to"], limit_page_length=0)
		rate_count = sum(not row.valid_to or str(row.valid_to) >= today() for row in rates)
	return {"company": company, "currency": frappe.get_cached_value("Company", company, "default_currency"),
		"counts": counts, "submitted_amount": flt(submitted.amount) if submitted else 0,
		"billed_trips": int(submitted.trips or 0) if submitted else 0,
		"draft_amount": flt(drafts.amount) if drafts else 0,
		"ready_count": len(ready) if ready is not None else None, "ready": ready[:6] if ready is not None else [],
		"rate_count": rate_count, "recent": recent,
		"batch_mode": bool(setting("batch_freight_billing")), "service_item": setting("transport_service_item"),
		"can_create": frappe.has_permission("Freight Billing Batch", "create"),
		"rate_access": frappe.has_permission("Freight Rate Card", "read"),
		"settings_access": frappe.has_permission("Fleet Pulse Settings", "read")}
