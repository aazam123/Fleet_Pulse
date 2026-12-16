# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from fleet_pulse.fleet_pluse.doctype.fleet_vehicle.fleet_vehicle import update_odometer
from fleet_pulse.utils import setting


class VehicleMaintenanceLog(Document):
	def validate(self):
		if self.stock_entry:
			frappe.throw(_("Stock Entry is created automatically when spares are issued"))
		vehicle = frappe.db.get_value(
			"Fleet Vehicle", self.vehicle, ["company", "current_odometer"], as_dict=True
		)
		if self.company and self.company != vehicle.company:
			frappe.throw(_("Vehicle and maintenance companies must match"))
		self.company = vehicle.company
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		self.odometer_at_service = flt(self.odometer_at_service) or vehicle.current_odometer
		if getdate(self.service_date) > getdate():
			frappe.throw(_("Service Date cannot be in the future"))
		self.validate_links()
		self.calculate_cost()

	def validate_links(self):
		if self.service_schedule and self.maintenance_type != "Preventive Service":
			frappe.throw(_("Only preventive services can update a service schedule"))
		if self.breakdown_ticket and self.maintenance_type != "Breakdown Repair":
			frappe.throw(_("Only a breakdown repair can resolve a ticket"))
		if self.maintenance_type == "Breakdown Repair" and not self.breakdown_ticket:
			frappe.throw(_("A breakdown repair needs its Breakdown Ticket"))
		if self.service_schedule:
			plan = frappe.get_doc("Vehicle Service Schedule", self.service_schedule, for_update=True)
			if plan.vehicle != self.vehicle or plan.disabled:
				frappe.throw(_("Service Schedule {0} is not active for this vehicle").format(plan.name))
			if flt(self.odometer_at_service) < flt(plan.initial_service_km):
				frappe.throw(_("Service reading cannot precede the schedule's initial reading"))
			self.flags.plan = plan
		if self.breakdown_ticket:
			ticket = frappe.get_doc("Breakdown Ticket", self.breakdown_ticket, for_update=True)
			if ticket.vehicle != self.vehicle or ticket.docstatus != 1 or ticket.status not in ("Open", "Under Repair"):
				frappe.throw(_("Breakdown Ticket {0} is not open for this vehicle").format(ticket.name))
			if getdate(self.service_date) < getdate(ticket.reported_on) or flt(self.odometer_at_service) < flt(ticket.odometer):
				frappe.throw(_("Repair date and reading cannot precede the breakdown"))
			self.flags.ticket = ticket

	def calculate_cost(self):
		precision = self.precision("total_cost")
		total = flt(self.labor_cost, precision)
		for row in self.spares_used:
			if flt(row.qty) <= 0 or flt(row.rate) <= 0:
				frappe.throw(_("Row {0}: spare quantity and rate must be positive").format(row.idx))
			if frappe.get_cached_value("Warehouse", row.warehouse, "company") != self.company:
				frappe.throw(_("Warehouse {0} does not belong to {1}").format(row.warehouse, self.company))
			if not frappe.get_cached_value("Item", row.item_code, "is_stock_item"):
				frappe.throw(_("Item {0} is not a stock item").format(row.item_code))
			row.amount = flt(flt(row.qty) * flt(row.rate), precision)
			total += row.amount
		self.total_cost = flt(total, precision)

	def on_submit(self):
		self.make_stock_issue()
		update_odometer(self.vehicle, self.odometer_at_service)
		if self.service_schedule:
			self.flags.plan.refresh_history()
		if self.breakdown_ticket:
			self.flags.ticket.resolve(self.name)

	def before_cancel(self):
		previous = self.get_doc_before_save()
		self.vehicle = previous.vehicle
		self.company = previous.company
		self.stock_entry = previous.stock_entry
		self.service_schedule = previous.service_schedule
		self.breakdown_ticket = previous.breakdown_ticket

	def on_cancel(self):
		if self.stock_entry:
			entry = frappe.get_doc("Stock Entry", self.stock_entry, for_update=True)
			if entry.docstatus == 1:
				entry.cancel()
		if self.service_schedule:
			frappe.get_doc("Vehicle Service Schedule", self.service_schedule, for_update=True).refresh_history()
		if self.breakdown_ticket:
			frappe.get_doc("Breakdown Ticket", self.breakdown_ticket, for_update=True).reopen()

	def make_stock_issue(self):
		if not self.spares_used:
			return
		stock_entry_type = setting("spare_issue_type")
		if not stock_entry_type:
			frappe.throw(_("Configure Spare Issue Type in Fleet Pulse Settings before issuing spares"))
		purpose = frappe.db.get_value("Stock Entry Type", stock_entry_type, "purpose")
		if purpose != "Material Issue":
			frappe.throw(_("{0} is not a Material Issue type").format(stock_entry_type))

		company = frappe.get_cached_doc("Company", self.company)
		entry = frappe.new_doc("Stock Entry")
		entry.stock_entry_type = stock_entry_type
		entry.purpose = purpose
		entry.company = self.company
		entry.set_posting_time = 1
		entry.posting_date = self.service_date
		for row in self.spares_used:
			stock_uom = frappe.get_cached_value("Item", row.item_code, "stock_uom")
			entry.append(
				"items",
				{
					"item_code": row.item_code,
					"qty": row.qty,
					"s_warehouse": row.warehouse,
					"expense_account": company.stock_adjustment_account,
					"cost_center": company.cost_center,
					"uom": stock_uom,
					"stock_uom": stock_uom,
					"conversion_factor": 1,
				},
			)
		entry.insert()
		entry.submit()
		self.db_set("stock_entry", entry.name)
