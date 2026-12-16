import frappe
from frappe import _
from frappe.utils import flt, getdate


MODES = ("Payable to Driver", "Recovery from Driver", "Settled / Zero")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.company:
		frappe.throw(_("Please select a Company."))
	if filters.from_date and filters.to_date and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date cannot be later than To Date."))
	if filters.settlement_mode and filters.settlement_mode not in MODES:
		frappe.throw(_("Invalid Settlement Mode."))
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	data = get_data(filters, currency)
	return get_columns(), data, None, get_chart_data(data), get_report_summary(data, currency)


def get_columns():
	return [
		{"label": _("Driver"), "fieldname": "driver", "fieldtype": "Link", "options": "Employee", "width": 140},
		{"label": _("Driver Name"), "fieldname": "driver_name", "fieldtype": "Data", "width": 170},
		{"label": _("Settlements"), "fieldname": "settlement_count", "fieldtype": "Int", "width": 110},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
		*[
			{"label": _(label), "fieldname": field, "fieldtype": "Currency", "options": "currency", "width": width}
			for field, label, width in [
				("total_trip_advance", "Total Trip Advance", 155),
				("total_driver_expense", "Total Driver Expense", 165),
				("net_payable_to_driver", "Net Payable / Recovery", 175),
			]
		],
		{"label": _("Settlement Mode"), "fieldname": "settlement_mode", "fieldtype": "Data", "width": 165},
	]


def get_data(filters, currency):
	conditions = [["docstatus", "=", 1], ["company", "=", filters.company]]
	if filters.driver:
		conditions.append(["driver", "=", filters.driver])
	if filters.from_date:
		conditions.append(["posting_date", ">=", filters.from_date])
	if filters.to_date:
		conditions.append(["posting_date", "<=", filters.to_date])
	# Apply record permissions before grouping; raw SQL would bypass them.
	rows = frappe.get_list("Driver Settlement", filters=conditions,
		fields=["driver", "total_trip_advance", "total_driver_expense"], limit_page_length=0)
	grouped = {}
	for row in rows:
		result = grouped.setdefault(row.driver, {"driver": row.driver, "settlement_count": 0,
			"total_trip_advance": 0, "total_driver_expense": 0, "currency": currency})
		result["settlement_count"] += 1
		result["total_trip_advance"] += flt(row.total_trip_advance)
		result["total_driver_expense"] += flt(row.total_driver_expense)
	names = {}
	if grouped and frappe.has_permission("Employee", "read"):
		names = {row.name: row.employee_name for row in frappe.get_list("Employee",
			filters={"name": ["in", list(grouped)]}, fields=["name", "employee_name"], limit_page_length=0)}
	precision = frappe.get_precision("Driver Settlement", "net_payable_to_driver", currency=currency)
	data = []
	for driver in sorted(grouped):
		row = grouped[driver]
		row["driver_name"] = names.get(driver) or driver
		row["total_trip_advance"] = flt(row["total_trip_advance"], precision)
		row["total_driver_expense"] = flt(row["total_driver_expense"], precision)
		net = flt(row["total_driver_expense"] - row["total_trip_advance"], precision)
		row["net_payable_to_driver"] = net
		row["settlement_mode"] = MODES[0] if net > 0 else MODES[1] if net < 0 else MODES[2]
		if not filters.settlement_mode or filters.settlement_mode == row["settlement_mode"]:
			data.append(row)
	return data


def get_chart_data(data):
	if not data:
		return None
	rows = data[:10]
	return {"type": "bar", "data": {"labels": [row["driver_name"] for row in rows],
		"datasets": [{"name": _(label), "values": [row[field] for row in rows]} for field, label in [
			("total_trip_advance", "Trip Advance"), ("total_driver_expense", "Driver Expense"),
			("net_payable_to_driver", "Net Payable / Recovery")]]}}


def get_report_summary(data, currency):
	return [{"value": value, "label": _(label), "datatype": "Currency", "currency": currency, "indicator": color}
		for value, label, color in [
			(sum(row["total_trip_advance"] for row in data), "Total Trip Advance", "Blue"),
			(sum(row["total_driver_expense"] for row in data), "Total Driver Expense", "Orange"),
			(sum(max(row["net_payable_to_driver"], 0) for row in data), "Net Payable to Drivers", "Red"),
			(sum(max(-row["net_payable_to_driver"], 0) for row in data), "Net Recovery from Drivers", "Green"),
		]]
