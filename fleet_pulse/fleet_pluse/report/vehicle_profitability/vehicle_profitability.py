import frappe
from frappe import _
from frappe.utils import flt, getdate, add_days


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if filters.get("from_date") and filters.get("to_date") and getdate(filters.to_date) < getdate(filters.from_date):
		frappe.throw(_("To Date cannot be earlier than From Date."))
	columns = get_columns()
	data = get_data(filters)
	chart = get_chart_data(data)
	return columns, data, None, chart


def get_columns():
	return [
		{
			"label": _("Vehicle"),
			"fieldname": "vehicle",
			"fieldtype": "Link",
			"options": "Fleet Vehicle",
			"width": 150,
		},
		{
			"label": _("Vehicle Type"),
			"fieldname": "vehicle_type",
			"fieldtype": "Data",
			"width": 120,
		},
		{
			"label": _("Trips"),
			"fieldname": "trip_count",
			"fieldtype": "Int",
			"width": 80,
		},
		{
			"label": _("Total KM"),
			"fieldname": "total_km",
			"fieldtype": "Float",
			"width": 110,
		},
		{
			"label": _("Revenue"),
			"fieldname": "revenue",
			"fieldtype": "Currency",
			"width": 135,
		},
		{
			"label": _("Fuel Cost"),
			"fieldname": "fuel_cost",
			"fieldtype": "Currency",
			"width": 130,
		},
		{
			"label": _("Maintenance Cost"),
			"fieldname": "maintenance_cost",
			"fieldtype": "Currency",
			"width": 150,
		},
		{
			"label": _("Net Profit"),
			"fieldname": "net_profit",
			"fieldtype": "Currency",
			"width": 140,
		},
		{
			"label": _("Margin (%)"),
			"fieldname": "profit_margin_pct",
			"fieldtype": "Percent",
			"width": 110,
		},
	]


def get_data(filters):
	vehicle_filters = {}
	if filters.get("vehicle"):
		vehicle_filters["name"] = filters.get("vehicle")
	if filters.get("vehicle_type"):
		vehicle_filters["vehicle_type"] = filters.get("vehicle_type")

	vehicles = frappe.get_list(
		"Fleet Vehicle",
		filters=vehicle_filters,
		fields=["name", "vehicle_no", "vehicle_type"],
		order_by="name asc",
	)
	if not vehicles:
		return []

	vehicle_names = [v.name for v in vehicles]

	trip_map = get_trip_metrics(vehicle_names, filters)
	fuel_map = get_fuel_metrics(vehicle_names, filters)
	maintenance_map = get_maintenance_metrics(vehicle_names, filters)

	rows = []
	for v in vehicles:
		t = trip_map.get(v.name, {})
		trip_count = int(t.get("trip_count") or 0)
		total_km = flt(t.get("total_km"), 2)
		revenue = flt(t.get("revenue"), 2)
		fuel_cost = flt(fuel_map.get(v.name), 2)
		maintenance_cost = flt(maintenance_map.get(v.name), 2)

		net_profit = flt(revenue - fuel_cost - maintenance_cost, 2)
		margin_pct = flt((net_profit / revenue) * 100, 2) if revenue > 0 else 0.0

		# Skip zero-activity rows unless a specific vehicle is filtered
		if not filters.get("vehicle") and not any(
			[trip_count, revenue, fuel_cost, maintenance_cost]
		):
			continue

		rows.append(
			{
				"vehicle": v.name,
				"vehicle_type": v.vehicle_type,
				"trip_count": trip_count,
				"total_km": total_km,
				"revenue": revenue,
				"fuel_cost": fuel_cost,
				"maintenance_cost": maintenance_cost,
				"net_profit": net_profit,
				"profit_margin_pct": margin_pct,
			}
		)

	return rows


def get_trip_metrics(vehicles, filters):
	return get_metrics("Trip Sheet", vehicles, filters, "dispatch_datetime", ["count(name) as trip_count", "sum(distance_km) as total_km", "sum(freight_amount) as revenue"])


def get_fuel_metrics(vehicles, filters):
	return {vehicle: row.fuel_cost for vehicle, row in get_metrics("Fuel Log", vehicles, filters, "posting_date", ["sum(total_amount) as fuel_cost"]).items()}


def get_maintenance_metrics(vehicles, filters):
	return {vehicle: row.maintenance_cost for vehicle, row in get_metrics("Vehicle Maintenance Log", vehicles, filters, "service_date", ["sum(total_cost) as maintenance_cost"]).items()}


def get_metrics(doctype, vehicles, filters, date_field, fields):
	conditions = [["docstatus", "=", 1], ["vehicle", "in", vehicles]]
	if filters.get("from_date"):
		conditions.append([date_field, ">=", filters.from_date])
	if filters.get("to_date"):
		conditions.append([date_field, "<", add_days(filters.to_date, 1)])
	rows = frappe.get_list(doctype, filters=conditions, fields=["vehicle", *fields], group_by="vehicle", limit_page_length=0)
	return {row.vehicle: row for row in rows}


def get_chart_data(data):
	if not data:
		return None

	top_rows = data[:10]
	return {
		"data": {
			"labels": [r["vehicle"] for r in top_rows],
			"datasets": [
				{"name": _("Revenue"), "values": [r["revenue"] for r in top_rows]},
				{"name": _("Fuel Cost"), "values": [r["fuel_cost"] for r in top_rows]},
				{"name": _("Maintenance Cost"), "values": [r["maintenance_cost"] for r in top_rows]},
				{"name": _("Net Profit"), "values": [r["net_profit"] for r in top_rows]},
			],
		},
		"type": "bar",
	}