import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate


class DriverSettlement(Document):
	def validate(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("To Date cannot be earlier than From Date."))
		if getdate(self.posting_date) < getdate(self.to_date):
			frappe.throw(_("Posting Date must be on or after the settlement period."))
		company = frappe.db.get_value("Employee", self.driver, "company", for_update=True)
		if not self.company:
			self.company = company
		if company != self.company:
			frappe.throw(_("Driver and settlement must belong to the same company."))
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		previous = self.get_doc_before_save()
		self.journal_entry = previous.journal_entry if previous else None
		self.legacy_snapshot = previous.legacy_snapshot if previous else None
		if not self.trips:
			frappe.throw(_("Please add at least one Trip Sheet."))
		seen = set()
		precision = self.precision("net_payable_to_driver")
		for row in self.trips:
			if not row.trip_sheet or row.trip_sheet in seen:
				frappe.throw(_("Select a different Trip Sheet in every row."))
			seen.add(row.trip_sheet)
			trip = frappe.get_doc("Trip Sheet", row.trip_sheet, for_update=True)
			trip.check_permission("read")
			if trip.docstatus != 1 or trip.driver != self.driver or trip.company != self.company:
				frappe.throw(_("Trip {0} must be submitted for this company and driver.").format(trip.name))
			if not getdate(self.from_date) <= getdate(trip.arrival_datetime) <= getdate(self.to_date):
				frappe.throw(_("Trip {0} arrived outside the settlement period.").format(trip.name))
			if frappe.db.get_value("Driver Settlement Trip", {"trip_sheet": trip.name, "parent": ["!=", self.name], "docstatus": 1}, "parent", for_update=True):
				frappe.throw(_("Trip {0} has already been settled.").format(trip.name))
			row.lr_number, row.vehicle = trip.lr_number, trip.vehicle
			row.trip_advance = flt(trip.advance_given, precision)
			row.driver_expense = flt(row.driver_expense, precision)
			if row.driver_expense < 0:
				frappe.throw(_("Driver Expense cannot be negative."))
			row.settlement_amount = flt(row.driver_expense - row.trip_advance, precision)
		self.total_trip_advance = flt(sum(row.trip_advance for row in self.trips), precision)
		self.total_driver_expense = flt(sum(row.driver_expense for row in self.trips), precision)
		self.net_payable_to_driver = flt(self.total_driver_expense - self.total_trip_advance, precision)
		self.settlement_mode = "Payable to Driver" if self.net_payable_to_driver > 0 else "Recovery from Driver" if self.net_payable_to_driver < 0 else "Settled / Zero"

	def on_submit(self):
		if not self.net_payable_to_driver:
			return
		company = frappe.get_cached_doc("Company", self.company)
		expense = self.expense_account or company.default_expense_account
		payment = self.payment_account or company.default_cash_account or company.default_bank_account
		if not expense or not payment:
			frappe.msgprint(_("Default Expense or Cash/Bank account missing. No Journal Entry created."), indicator="orange")
			return
		for account_name, expected in [(expense, "Expense"), (payment, "Payment")]:
			account = frappe.get_cached_doc("Account", account_name)
			if account.company != self.company or account.is_group or account.disabled or account.account_currency != self.currency:
				frappe.throw(_("Account {0} must be an active company-currency ledger of this company.").format(account_name))
			if expected == "Expense" and account.root_type != "Expense":
				frappe.throw(_("Select an Expense ledger."))
			if expected == "Payment" and account.account_type not in ("Cash", "Bank"):
				frappe.throw(_("Select a Cash or Bank ledger."))
		entry = frappe.new_doc("Journal Entry")
		entry.company, entry.posting_date = self.company, self.posting_date
		entry.user_remark = _("Driver Settlement {0} for {1} ({2})").format(self.name, self.driver, self.settlement_mode)
		amount = self.net_payable_to_driver
		entry.append("accounts", {"account": expense, "cost_center": company.cost_center, "debit_in_account_currency": max(amount, 0), "credit_in_account_currency": max(-amount, 0)})
		entry.append("accounts", {"account": payment, "debit_in_account_currency": max(-amount, 0), "credit_in_account_currency": max(amount, 0)})
		entry.insert()
		self.db_set("journal_entry", entry.name)

	def before_cancel(self):
		self.journal_entry = self.get_doc_before_save().journal_entry
		if self.journal_entry and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus", for_update=True) == 1:
			frappe.throw(_("Cancel submitted Journal Entry {0} before cancelling this settlement.").format(self.journal_entry))

	def on_cancel(self):
		if self.journal_entry and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus") == 0:
			name = self.journal_entry
			self.db_set("journal_entry", None)
			frappe.delete_doc("Journal Entry", name)

	@frappe.whitelist()
	def get_unsettled_trips(self):
		self.check_permission("create" if self.is_new() else "write")
		if self.docstatus or not self.driver or not self.company or not self.from_date or not self.to_date:
			frappe.throw(_("Select driver, company and dates on a draft settlement first."))
		settled = frappe.get_all("Driver Settlement Trip", filters={"docstatus": 1}, pluck="trip_sheet")
		trips = frappe.get_list("Trip Sheet", filters={"driver": self.driver, "company": self.company, "docstatus": 1, "arrival_datetime": ["between", [self.from_date, self.to_date]]}, fields=["name", "lr_number", "vehicle", "advance_given"], limit_page_length=0)
		self.set("trips", [])
		for trip in trips:
			if trip.name not in settled:
				expense = frappe.db.get_value("Trip Expense Detail", {"parenttype": "Trip Sheet", "parent": trip.name, "paid_by": "Driver"}, "sum(amount)") or 0
				self.append("trips", {"trip_sheet": trip.name, "lr_number": trip.lr_number, "vehicle": trip.vehicle, "trip_advance": trip.advance_given, "driver_expense": expense})


def validate_trip_cancellation(trip_sheet):
	if frappe.db.exists("Driver Settlement Trip", {"trip_sheet": trip_sheet, "docstatus": 1}):
		frappe.throw(_("Cancel the submitted Driver Settlement before cancelling this trip."))
