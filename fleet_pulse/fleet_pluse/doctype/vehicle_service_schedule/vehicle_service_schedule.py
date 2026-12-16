# Copyright (c) 2026, AM and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from fleet_pulse.fleet_pluse.doctype.fleet_vehicle.fleet_vehicle import alert_user
from fleet_pulse.utils import get_alert_recipients


class VehicleServiceSchedule(Document):
	def before_naming(self):
		self.service_name = (self.service_name or "").strip()

	def validate(self):
		self.alert_before_km = flt(self.alert_before_km)
		if flt(self.interval_km) <= 0:
			frappe.throw(_("Interval (KM) must be greater than zero"))
		if flt(self.alert_before_km) >= flt(self.interval_km):
			frappe.throw(_("Alert Before (KM) must be smaller than the service interval"))
		vehicle = frappe.db.get_value("Fleet Vehicle", self.vehicle, ["company", "current_odometer"], as_dict=True)
		self.company = vehicle.company
		previous = self.get_doc_before_save()
		if previous:
			self.last_service_km = previous.last_service_km
		else:
			self.initial_service_km = flt(self.initial_service_km) or flt(self.last_service_km)
			if self.initial_service_km > flt(vehicle.current_odometer):
				frappe.throw(_("Last Service KM cannot exceed the current odometer"))
			self.last_service_km = self.initial_service_km
		self.next_due_km = flt(self.last_service_km) + flt(self.interval_km)
		if previous and (self.disabled or previous.next_due_km != self.next_due_km or previous.alert_before_km != self.alert_before_km):
			_close_alerts(previous)

	def refresh_history(self):
		"""Recompute from submitted services, including after cancellation of an older log."""
		latest = frappe.db.get_value(
			"Vehicle Maintenance Log",
			{"service_schedule": self.name, "docstatus": 1},
			"odometer_at_service",
			order_by="odometer_at_service desc",
			for_update=True,
		)
		reading = flt(self.initial_service_km if latest is None else latest)
		if reading != self.last_service_km:
			_close_alerts(self)
			self.db_set(
				{"last_service_km": reading, "next_due_km": reading + flt(self.interval_km)}, notify=True
			)


def check_service_due():
	"""Daily job for schedules inside their warning distance or already past due."""
	recipients = get_alert_recipients()
	if not recipients:
		return
	schedule = frappe.qb.DocType("Vehicle Service Schedule")
	vehicle = frappe.qb.DocType("Fleet Vehicle")
	due = (
		frappe.qb.from_(schedule)
		.join(vehicle)
		.on(vehicle.name == schedule.vehicle)
		.select(schedule.name, schedule.vehicle, schedule.service_name, schedule.next_due_km, vehicle.current_odometer)
		.where(
			(schedule.disabled == 0)
			& (vehicle.status != "Inactive")
			& (vehicle.current_odometer >= schedule.next_due_km - schedule.alert_before_km)
		)
	).run(as_dict=True)
	for plan in due:
		description = _description(plan)
		for user in recipients:
			alert_user("Vehicle Service Schedule", plan.name, description, user, plan.current_odometer >= plan.next_due_km)


def _description(schedule):
	return _("{0} for {1}: due at {2} KM").format(
		schedule.service_name, schedule.vehicle, flt(schedule.next_due_km)
	)


def _close_alerts(schedule):
	filters = {
		"reference_type": "Vehicle Service Schedule",
		"reference_name": schedule.name,
		"description": _description(schedule),
		"status": "Open",
	}
	for name in frappe.get_all("ToDo", filters=filters, pluck="name"):
		task = frappe.get_doc("ToDo", name)
		task.status = "Closed"
		task.save(ignore_permissions=True)
