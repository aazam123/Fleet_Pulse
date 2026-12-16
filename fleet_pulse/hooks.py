app_name = "fleet_pulse"
app_title = "Fleet Pluse"
app_publisher = "AM"
app_description = "Fleet operations, dispatch, workshop and freight billing"
app_email = "aazam@gmail.com"
app_license = "mit"

required_apps = ["erpnext"]

app_include_js = ["fleet_navigation.bundle.js"]

doc_events = {
	"Journal Entry": {
		"before_cancel": "fleet_pulse.driver_settlement.events.allow_settlement_voucher_cancellation",
	},
	"Sales Invoice": {
		"on_cancel": "fleet_pulse.freight_billing.doctype.freight_billing_batch.freight_billing_batch.allow_batch_invoice_cancellation",
	},
}

fixtures = [
	{"dt": "Role", "filters": [["name", "in", ["Fleet Manager", "Fleet User"]]]},
	{"dt": "Workflow State", "filters": [["name", "in", ["Draft", "Scheduled", "In Transit", "Delivered", "POD Received", "Cancelled", "Pending Approval", "Approved", "Rejected"]]]},
	{"dt": "Workflow Action Master", "filters": [["name", "in", ["Schedule", "Dispatch", "Mark Delivered", "Receive POD", "Cancel", "Request Approval", "Approve", "Reject", "Revise"]]]},
	{"dt": "Workflow", "filters": [["name", "in", ["Trip Sheet", "Tyre Movement Approval", "Vehicle Compliance Approval"]]]},
	{"dt": "Custom Field", "filters": [["dt", "in", ["Tyre Movement Log", "Vehicle Compliance Log"]], ["fieldname", "=", "workflow_state"]]},
]

scheduler_events = {
	"daily": [
		"fleet_pulse.tyre_and_compliance.tasks.send_vehicle_document_expiry_alerts",
		"fleet_pulse.fleet_pluse.doctype.vehicle_service_schedule.vehicle_service_schedule.check_service_due",
	]
}
