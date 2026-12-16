import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, getdate

from fleet_pulse.utils import expiry_fields, setting


@frappe.whitelist()
def get_dashboard():
	frappe.has_permission("Tyre Asset", "read", throw=True)
	tyres = frappe.get_list("Tyre Asset", fields=["name", "status", "total_km_run", "km_since_retread", "expected_life_km"], limit_page_length=0)
	statuses = {}
	for tyre in tyres:
		statuses[tyre.status] = statuses.get(tyre.status, 0) + 1
	window = cint(setting("document_expiry_days"))
	fields = expiry_fields()
	vehicles = None
	if frappe.has_permission("Fleet Vehicle", "read"):
		vehicles = frappe.get_list("Fleet Vehicle", fields=["name", *fields], filters={"status": ["!=", "Inactive"]}, limit_page_length=0)
	alerts, valid, expired, missing = [], 0, 0, 0
	cutoff = getdate(add_days(getdate(), window))
	for vehicle in vehicles or []:
		for field, label in fields.items():
			if not vehicle[field]:
				missing += 1
				continue
			expiry = getdate(vehicle[field])
			if expiry < getdate():
				expired += 1
			elif expiry > cutoff:
				valid += 1
			if expiry <= cutoff:
				alerts.append({"vehicle": vehicle.name, "document": label, "expiry": str(expiry), "days": date_diff(expiry, getdate())})
	alerts.sort(key=lambda row: row["expiry"])
	pending, activity = {}, []
	for dt in ("Tyre Movement Log", "Vehicle Compliance Log"):
		if not frappe.has_permission(dt, "read"):
			pending[dt] = None
			continue
		count = frappe.get_list(dt, fields=["count(name) as total"], filters={"docstatus": 0, "workflow_state": "Pending Approval"})
		pending[dt] = count[0].total if count else 0
		for row in frappe.get_list(dt, fields=["name", "vehicle", "workflow_state", "modified"], order_by="modified desc", limit_page_length=5):
			activity.append({**row, "doctype": dt})
	activity.sort(key=lambda row: str(row["modified"]), reverse=True)
	records = [{"doctype": "Tyre Asset", "count": len(tyres)}]
	for dt in ("Tyre Movement Log", "Vehicle Compliance Log"):
		if frappe.has_permission(dt, "read"):
			count = frappe.get_list(dt, fields=["count(name) as total"])
			records.append({"doctype": dt, "count": count[0].total if count else 0})
	setup = [dt for dt in ("Fleet Pulse Settings", "Workflow") if frappe.has_permission(dt, "read")]
	return {
		"total": len(tyres), "statuses": statuses,
		"records": records, "setup": setup,
		"life_due": sum(bool(t.expected_life_km) and t.km_since_retread >= t.expected_life_km for t in tyres),
		"window": window, "vehicle_access": vehicles is not None,
		"valid": valid, "expired": expired, "missing": missing, "due": len(alerts) - expired,
		"alerts": alerts[:6], "pending": pending, "activity": activity[:6],
		"links": [dt for dt in ("Tyre Asset", "Tyre Movement Log", "Vehicle Compliance Log", "Fleet Vehicle", "ToDo") if frappe.has_permission(dt, "read")],
	}
