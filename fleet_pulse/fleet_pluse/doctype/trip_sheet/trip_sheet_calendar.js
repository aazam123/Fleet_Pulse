frappe.views.calendar["Trip Sheet"] = {
	get_events_method: "fleet_pulse.fleet_pluse.doctype.trip_sheet.trip_sheet.get_events",
	field_map: {
		start: "scheduled_departure",
		end: "scheduled_arrival",
		id: "name",
		title: "vehicle",
		allDay: 0,
	},
	gantt: false,
	options: {editable: false},
};
