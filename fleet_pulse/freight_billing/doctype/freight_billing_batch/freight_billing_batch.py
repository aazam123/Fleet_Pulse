import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from fleet_pulse.fleet_pluse.doctype.fleet_pulse_settings.fleet_pulse_settings import validate_service_item
from fleet_pulse.utils import setting


class FreightBillingBatch(Document):
	def validate(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("To Date cannot be earlier than From Date."))
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		previous = self.get_doc_before_save()
		self.sales_invoice = previous.sales_invoice if previous else None
		if not self.items:
			frappe.throw(_("Please add at least one Trip Sheet."))
		seen = set()
		precision = self.precision("total_billing_amount")
		# Lock in a stable order so concurrent batches cannot bill a trip twice.
		for name in sorted({row.trip_sheet for row in self.items if row.trip_sheet}):
			frappe.db.get_value("Trip Sheet", name, "name", for_update=True)
		for row in self.items:
			if not row.trip_sheet or row.trip_sheet in seen:
				frappe.throw(_("Every billing row must have a different Trip Sheet."))
			seen.add(row.trip_sheet)
			trip = frappe.get_doc("Trip Sheet", row.trip_sheet)
			trip.check_permission("read")
			if trip.docstatus != 1 or trip.customer != self.customer or trip.company != self.company:
				frappe.throw(_("Trip {0} must be submitted for this customer and company.").format(trip.name))
			if not trip.arrival_datetime or not getdate(self.from_date) <= getdate(trip.arrival_datetime) <= getdate(self.to_date):
				frappe.throw(_("Trip {0} is outside the billing period.").format(trip.name))
			if trip.sales_invoice or frappe.db.exists("Freight Billing Item", {"trip_sheet": trip.name, "docstatus": 1, "parent": ["!=", self.name]}):
				frappe.throw(_("Trip {0} has already been invoiced or batched.").format(trip.name))
			if not trip.pod_attached or not trip.pod_document or not frappe.db.exists("File", {"attached_to_doctype": "Trip Sheet", "attached_to_name": trip.name, "file_url": trip.pod_document}):
				frappe.throw(_("Attach the signed POD to Trip {0} before billing.").format(trip.name))
			row.lr_number, row.vehicle, row.distance_km = trip.lr_number, trip.vehicle, trip.distance_km
			if row.weight_tons is None:
				row.weight_tons = trip.weight_ton
			if flt(row.weight_tons) < 0 or flt(row.billed_amount) < 0:
				frappe.throw(_("Weight and billed amount cannot be negative."))
			if not flt(row.billed_amount):
				row.billed_amount = self.get_rate_card_or_trip_freight(trip, row)
			row.billed_amount = flt(row.billed_amount, precision)
			if row.billed_amount <= 0:
				frappe.throw(_("Billed amount must be positive."))
		self.total_trips = len(self.items)
		self.total_billing_amount = flt(sum(row.billed_amount for row in self.items), precision)

	def get_rate_card_or_trip_freight(self, trip, row):
		vehicle_type = frappe.db.get_value("Fleet Vehicle", trip.vehicle, "vehicle_type")
		cards = frappe.get_all("Freight Rate Card", filters={"company": self.company, "customer": self.customer,
			"route": trip.route, "vehicle_type": vehicle_type, "is_active": 1, "valid_from": ["<=", self.posting_date]},
			fields=["billing_basis", "rate", "valid_to"], order_by="valid_from desc, name asc")
		for card in cards:
			if card.valid_to and getdate(card.valid_to) < getdate(self.posting_date):
				continue
			if card.billing_basis == "Fixed Trip":
				return flt(card.rate)
			quantity = flt(row.distance_km) if card.billing_basis == "Per KM" else flt(row.weight_tons)
			if quantity > 0:
				return quantity * flt(card.rate)
			break
		return flt(trip.freight_amount)

	def on_submit(self):
		item = setting("transport_service_item")
		if not item:
			frappe.throw(_("Set Transport Service Item in Fleet Pulse Settings before billing."))
		validate_service_item(item)
		invoice = frappe.new_doc("Sales Invoice")
		invoice.update({"company": self.company, "customer": self.customer, "currency": self.currency,
			"posting_date": self.posting_date, "remarks": _("Freight Billing Batch {0}").format(self.name)})
		for row in self.items:
			invoice.append("items", {"item_code": item, "qty": 1, "rate": row.billed_amount,
				"description": _("Trip {0} | LR {1} | Vehicle {2} | KM {3}").format(row.trip_sheet, row.lr_number, row.vehicle, row.distance_km)})
		invoice.set_missing_values()
		invoice.insert()
		self.db_set("sales_invoice", invoice.name)
		for row in self.items:
			frappe.db.set_value("Trip Sheet", row.trip_sheet, {"sales_invoice": invoice.name, "billing_status": "Invoiced"})
			booking = frappe.db.get_value("Trip Sheet", row.trip_sheet, "booking")
			frappe.db.set_value("Freight Booking", booking, "status", "Invoiced")

	def before_cancel(self):
		self.sales_invoice = self.get_doc_before_save().sales_invoice
		if self.sales_invoice and frappe.db.get_value("Sales Invoice", self.sales_invoice, "docstatus", for_update=True) == 1:
			frappe.throw(_("Cancel the submitted Sales Invoice before cancelling this batch."))

	def on_cancel(self):
		invoice = self.sales_invoice
		for row in self.items:
			frappe.db.get_value("Trip Sheet", row.trip_sheet, "name", for_update=True)
			if frappe.db.get_value("Trip Sheet", row.trip_sheet, "sales_invoice") != invoice:
				frappe.throw(_("Trip invoice link changed; review before cancellation."))
			frappe.db.set_value("Trip Sheet", row.trip_sheet, {"sales_invoice": None, "billing_status": "Unbilled"})
			booking = frappe.db.get_value("Trip Sheet", row.trip_sheet, "booking")
			frappe.db.set_value("Freight Booking", booking, "status", "Trip Assigned")
		self.db_set("sales_invoice", None)
		if invoice and frappe.db.get_value("Sales Invoice", invoice, "docstatus") == 0:
			frappe.delete_doc("Sales Invoice", invoice)


def allow_batch_invoice_cancellation(doc, method=None):
	if frappe.db.exists("Freight Billing Batch", {"sales_invoice": doc.name, "docstatus": 1}):
		doc.ignore_linked_doctypes = tuple(doc.get("ignore_linked_doctypes") or ()) + ("Freight Billing Batch", "Trip Sheet")
