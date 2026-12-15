app_name = "fleet_pulse"
app_title = "Fleet Pluse"
app_publisher = "AM"
app_description = "Fleet operations, dispatch, workshop and freight billing"
app_email = "aazam@gmail.com"
app_license = "mit"

required_apps = ["erpnext"]

fixtures = [
	{"dt": "Role", "filters": [["name", "in", ["Fleet Manager", "Fleet User"]]]},
	{"dt": "Workflow State", "filters": [["name", "in", ["Draft", "Scheduled", "In Transit", "Delivered", "POD Received", "Cancelled"]]]},
	{"dt": "Workflow Action Master", "filters": [["name", "in", ["Schedule", "Dispatch", "Mark Delivered", "Receive POD", "Cancel"]]]},
	{"dt": "Workflow", "filters": [["name", "=", "Trip Sheet"]]},
]

scheduler_events = {
	"daily": [
		"fleet_pulse.fleet_pluse.doctype.fleet_vehicle.fleet_vehicle.check_document_expiry",
		"fleet_pulse.fleet_pluse.doctype.vehicle_service_schedule.vehicle_service_schedule.check_service_due",
	]
}
