import json

import frappe
from frappe.utils import flt


def execute():
	for old in frappe.db.sql("select * from `tabDriver Settlement`", as_dict=True):
		if old.get("legacy_snapshot"):
			continue
		rows = frappe.db.sql("select * from `tabDriver Settlement Trip` where parent=%s", old.name, as_dict=True)
		total_advance = total_expense = 0
		for row in rows:
			trip = frappe.db.get_value("Trip Sheet", row.trip_sheet, ["lr_number", "vehicle", "advance_given"], as_dict=True)
			expense = flt(row.get("driver_bhatta")) + flt(row.get("driver_toll")) + flt(row.get("other_reimbursements"))
			advance = flt(trip.advance_given)
			frappe.db.set_value("Driver Settlement Trip", row.name, {"lr_number": trip.lr_number, "vehicle": trip.vehicle, "trip_advance": advance, "driver_expense": expense, "settlement_amount": expense - advance}, update_modified=False)
			total_advance += advance
			total_expense += expense
		net = total_expense - total_advance
		frappe.db.set_value("Driver Settlement", old.name, {
			"legacy_snapshot": json.dumps({"settlement": old, "trips": rows}, default=str),
			"total_trip_advance": total_advance, "total_driver_expense": total_expense,
			"net_payable_to_driver": net, "settlement_mode": "Payable to Driver" if net > 0 else "Recovery from Driver" if net < 0 else "Settled / Zero",
			"expense_account": old.get("reimbursement_account"), "payment_account": old.get("payment_account"),
		}, update_modified=False)
