import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate

from fleet_pulse.utils import expiry_fields, setting


@frappe.whitelist()
def get_dashboard(company=None):
	frappe.has_permission("Fleet Vehicle", "read", throw=True)
	companies = frappe.get_list("Company", pluck="name", limit_page_length=0)
	if company and company not in companies:
		frappe.throw(_("Company not permitted."), frappe.PermissionError)
	company = company or (companies[0] if companies else None)
	if not company:
		frappe.throw(_("Create a company before using Fleet Dashboard."))
	base = {"company": company}

	def rows(doctype, fields, filters=None, order_by="modified desc", limit=0):
		if not frappe.has_permission(doctype, "read"):
			return None
		return frappe.get_list(doctype, fields=fields, filters={**base, **(filters or {})}, order_by=order_by, limit_page_length=limit)

	vehicles = rows("Fleet Vehicle", ["name", "status", "vehicle_type", "current_odometer", *expiry_fields()])
	trips = rows("Trip Sheet", ["name", "vehicle", "status", "customer", "scheduled_departure", "freight_amount"], {"docstatus": ["<", 2]}, "scheduled_departure desc")
	month = getdate().replace(day=1)
	fuel = rows("Fuel Log", ["total_amount", "liters"], {"docstatus": 1, "posting_date": ["between", [month, getdate()]]})
	status = {}
	for vehicle in vehicles or []:
		status[vehicle.status] = status.get(vehicle.status, 0) + 1
	alerts = []
	threshold = getdate(add_days(getdate(), int(setting("document_expiry_days") or 0)))
	for vehicle in vehicles or []:
		if vehicle.status == "Inactive":
			continue
		for field, label in expiry_fields().items():
			if vehicle[field] and getdate(vehicle[field]) <= threshold:
				alerts.append({"vehicle": vehicle.name, "document": label, "date": str(vehicle[field]), "expired": getdate(vehicle[field]) < getdate()})
	alerts.sort(key=lambda row: row["date"])
	groups = {}
	for group, doctypes in {
		"Masters": ["Fleet Vehicle", "Transport Route", "Fuel Station", "Tyre Asset"],
		"Operations": ["Freight Booking", "Trip Sheet", "Fuel Log", "Vehicle Maintenance Log", "Vehicle Service Schedule", "Breakdown Ticket", "Driver Settlement", "Vehicle EMI"],
	}.items():
		groups[group] = [{"label": dt, "url": "/app/" + frappe.scrub(dt).replace("_", "-")} for dt in doctypes if frappe.has_permission(dt, "read")]
	groups["Reports & Setup"] = []
	if frappe.has_permission("Fleet Vehicle", "report") and frappe.has_permission("Report", "read", doc="Vehicle Profitability"):
		groups["Reports & Setup"].append({"label": "Vehicle Profitability", "url": "/app/query-report/Vehicle%20Profitability"})
	if frappe.has_permission("Workflow", "read"):
		groups["Reports & Setup"].append({"label": "Trip Workflow", "url": "/app/workflow/Trip%20Sheet"})
	if frappe.has_permission("Fleet Pulse Settings", "read"):
		groups["Reports & Setup"].append({"label": "Fleet Pulse Settings", "url": "/app/fleet-pulse-settings"})
	dispatch = []
	for dt in ("Trip Sheet", "Freight Booking"):
		if frappe.has_permission(dt, "read"):
			count = frappe.get_list(dt, filters=base, fields=["count(name) as total"])
			dispatch.append({"doctype": dt, "count": count[0].total if count else 0})
	return {
		"company": company, "companies": companies,
		"groups": groups, "dispatch": dispatch,
		"currency": frappe.get_cached_value("Company", company, "default_currency"),
		"vehicles": len(vehicles or []), "statuses": status,
		"active_trips": sum(t.status == "In Transit" for t in trips) if trips is not None else None,
		"scheduled_trips": sum(t.status == "Scheduled" for t in trips) if trips is not None else None,
		"delivered_trips": sum(t.status in ("Delivered", "POD Received") for t in trips) if trips is not None else None,
		"fuel_cost": sum(flt(f.total_amount) for f in fuel) if fuel is not None else None,
		"fuel_liters": sum(flt(f.liters) for f in fuel) if fuel is not None else None,
		"trips": (trips or [])[:6], "alerts": alerts[:5],
		"can_read_trips": trips is not None,
		"links": [dt for dt in ["Trip Sheet", "Freight Booking", "Fleet Vehicle", "Fuel Log", "Vehicle Maintenance Log", "Driver Settlement"] if frappe.has_permission(dt, "read")],
	}
