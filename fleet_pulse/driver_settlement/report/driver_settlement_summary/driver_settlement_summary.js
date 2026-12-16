frappe.query_reports["Driver Settlement Summary"] = {
	filters: [
		{fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", reqd: 1, default: frappe.defaults.get_user_default("Company")},
		{fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.month_start()},
		{fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.month_end()},
		{fieldname: "driver", label: __("Driver"), fieldtype: "Link", options: "Employee", get_query: () => ({filters: {company: frappe.query_report.get_filter_value("company")}})},
		{fieldname: "settlement_mode", label: __("Settlement Mode"), fieldtype: "Select", options: "\nPayable to Driver\nRecovery from Driver\nSettled / Zero"},
	],
};
