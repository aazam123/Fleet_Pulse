frappe.query_reports["Freight Billing Summary"] = {
 filters: [
  {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", reqd: 1, default: frappe.defaults.get_user_default("Company")},
  {fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.month_start()},
  {fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.month_end()},
  {fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer"},
  {fieldname: "status", label: __("Batch Status"), fieldtype: "Select", options: "\nDraft\nSubmitted\nCancelled"},
 ]
};
