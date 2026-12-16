// Copyright (c) 2026, AM and contributors
// For license information, please see license.txt

frappe.query_reports["Vehicle Profitability"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_end(),
		},
		{
			fieldname: "vehicle",
			label: __("Vehicle"),
			fieldtype: "Link",
			options: "Fleet Vehicle",
		},
		{
			fieldname: "vehicle_type",
			label: __("Vehicle Type"),
			fieldtype: "Select",
			options: "\nTruck\nTrailer\nContainer\nTempo",
		},
	],
};