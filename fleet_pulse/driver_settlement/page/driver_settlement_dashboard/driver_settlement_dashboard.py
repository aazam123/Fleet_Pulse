import frappe
from frappe import _
from frappe.utils import flt

from fleet_pulse.driver_settlement.report.driver_settlement_summary.driver_settlement_summary import execute


@frappe.whitelist()
def get_dashboard(company=None):
	if not frappe.has_permission("Driver Settlement", "read"):
		frappe.throw(_("Not permitted to read Driver Settlement."), frappe.PermissionError)
	companies = frappe.get_list("Company", pluck="name", order_by="name", limit_page_length=0)
	company = company or frappe.defaults.get_user_default("Company")
	if company not in companies:
		if company:
			frappe.throw(_("Company is not accessible."), frappe.PermissionError)
		company = companies[0] if companies else None
	if not company:
		frappe.throw(_("No accessible Company found."))
	columns, drivers, message, chart, summary = execute({"company": company})
	rows = frappe.get_list("Driver Settlement", filters={"company": company},
		fields=["name", "driver", "posting_date", "docstatus", "net_payable_to_driver"],
		order_by="posting_date desc, modified desc", limit_page_length=10)
	counts = frappe.get_list("Driver Settlement", filters={"company": company},
		fields=["docstatus", "count(name) as total"], group_by="docstatus", limit_page_length=0)
	return {"company": company, "companies": companies,
		"currency": frappe.get_cached_value("Company", company, "default_currency"),
		"summary": summary, "drivers": len(drivers),
		"counts": {str(row.docstatus): row.total for row in counts},
		"recent": rows, "can_create": frappe.has_permission("Driver Settlement", "create"),
		"balances": [{"driver": row["driver"], "name": row["driver_name"],
			"amount": flt(row["net_payable_to_driver"]), "mode": row["settlement_mode"]}
			for row in sorted(drivers, key=lambda row: abs(row["net_payable_to_driver"]), reverse=True)[:6]]}
