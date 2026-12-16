import frappe
from frappe import _
from frappe.utils import flt, getdate


STATUSES = {"Draft": 0, "Submitted": 1, "Cancelled": 2}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.company:
		frappe.throw(_("Please select a Company."))
	if filters.from_date and filters.to_date and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date cannot be later than To Date."))
	if filters.status and filters.status not in STATUSES:
		frappe.throw(_("Invalid batch status."))
	conditions = [["company", "=", filters.company]]
	if filters.status:
		conditions.append(["docstatus", "=", STATUSES[filters.status]])
	for field, operator in [("from_date", ">="), ("to_date", "<=")]:
		if filters.get(field):
			conditions.append(["posting_date", operator, filters[field]])
	if filters.customer:
		conditions.append(["customer", "=", filters.customer])
	# Query through get_list so user and document permissions are applied.
	rows = frappe.get_list("Freight Billing Batch", filters=conditions,
		fields=["name", "customer", "posting_date", "from_date", "to_date", "total_trips", "total_billing_amount", "docstatus", "sales_invoice"],
		order_by="posting_date desc, name desc", limit_page_length=0)
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	precision = frappe.get_precision("Freight Billing Batch", "total_billing_amount", currency=currency)
	by_status = {status: 0 for status in STATUSES}
	for row in rows:
		row.currency = currency
		row.status = next(label for label, value in STATUSES.items() if value == row.docstatus)
		row.total_billing_amount = flt(row.total_billing_amount, precision)
		by_status[row.status] += row.total_billing_amount
	columns = [
		{"label": _("Batch"), "fieldname": "name", "fieldtype": "Link", "options": "Freight Billing Batch", "width": 180},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 180},
		*[{"label": _(label), "fieldname": field, "fieldtype": "Date", "width": 110} for field, label in [
			("posting_date", "Posting Date"), ("from_date", "Period From"), ("to_date", "Period To")]],
		{"label": _("Trips"), "fieldname": "total_trips", "fieldtype": "Int", "width": 80},
		{"label": _("Batch Base Amount"), "fieldname": "total_billing_amount", "fieldtype": "Currency", "options": "currency", "width": 160},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 110},
		{"label": _("Sales Invoice"), "fieldname": "sales_invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 180},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	chart = {"type": "bar", "data": {"labels": [_(status) for status in STATUSES],
		"datasets": [{"name": _("Batch Base Amount"), "values": [flt(by_status[status], precision) for status in STATUSES]}]}} if rows else None
	summary = [{"value": len(rows), "label": _("Batches"), "datatype": "Int", "indicator": "Blue"}]
	for status, color in [("Draft", "Orange"), ("Submitted", "Green"), ("Cancelled", "Red")]:
		summary.append({"value": flt(by_status[status], precision), "label": _("{0} Base Amount").format(_(status)),
			"datatype": "Currency", "currency": currency, "indicator": color})
	return columns, rows, _("Amounts are batch base values, not invoice taxes, payments or outstanding receivables."), chart, summary
