frappe.ui.form.on("Trip Sheet", {
	setup(frm) {
		frm.set_query("booking", () => ({filters: {docstatus: 1, status: "Confirmed"}}));
		frm.set_query("driver", () => ({filters: {company: frm.doc.company, status: "Active"}}));
		frm.set_query("vehicle", () => ({filters: {company: frm.doc.company, status: ["!=", "Inactive"]}}));
	},
	booking(frm) {
		if (!frm.doc.booking || frm.doc.stops?.length) return;
		return frappe.db.get_doc("Freight Booking", frm.doc.booking).then((booking) => {
			if (!booking.route || booking.name !== frm.doc.booking) return;
			return frappe.db.get_doc("Transport Route", booking.route).then((route) => {
				if (frm.doc.stops?.length || booking.name !== frm.doc.booking) return;
				frm.add_child("stops", {stop_type: "Pickup", location: route.origin_city, planned_at: frm.doc.scheduled_departure});
				frm.add_child("stops", {stop_type: "Drop", location: route.destination_city, planned_at: frm.doc.scheduled_arrival});
				frm.refresh_field("stops");
			});
		});
	},
	vehicle(frm) {
		if (!frm.doc.vehicle) return;
		const vehicle = frm.doc.vehicle;
		return frappe.db.get_value("Fleet Vehicle", vehicle, ["current_odometer", "assigned_driver"]).then(({message}) => {
			if (frm.doc.vehicle !== vehicle) return;
			frm.set_value("start_odometer", flt(message.current_odometer));
			if (message.assigned_driver) frm.set_value("driver", message.assigned_driver);
		});
	},
	freight_amount: calculate,
	start_odometer: distance,
	end_odometer: distance,
	pod_document(frm) {
		return frm.set_value("pod_attached", frm.doc.pod_document ? 1 : 0);
	},
	refresh(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.workflow_state === "In Transit") {
			for (const field of ["vehicle", "driver", "booking", "start_odometer"]) frm.set_df_property(field, "read_only", 1);
		}
		if (frm.doc.workflow_state !== "In Transit") return;
		frm.add_custom_button(__("Record Location"), () => {
			if (frm.is_dirty()) return frappe.msgprint(__("Save your changes before recording a location."));
			const dialog = new frappe.ui.Dialog({
				title: __("Record Location"),
				fields: [
					{fieldname: "latitude", fieldtype: "Float", label: __("Latitude"), reqd: 1},
					{fieldname: "longitude", fieldtype: "Float", label: __("Longitude"), reqd: 1},
				],
				primary_action_label: __("Save"),
				primary_action({latitude, longitude}) {
					return frappe.xcall("fleet_pulse.fleet_pluse.doctype.trip_sheet.trip_sheet.record_location", {
						name: frm.doc.name, latitude, longitude,
					}).then(() => {
						dialog.hide();
						frm.reload_doc();
					});
				},
			});
			if (navigator.geolocation) {
				dialog.set_secondary_action(() => navigator.geolocation.getCurrentPosition(
					({coords}) => {
						dialog.set_value("latitude", coords.latitude);
						dialog.set_value("longitude", coords.longitude);
					},
					() => frappe.msgprint(__("Location unavailable. Enter coordinates manually."))
				));
				dialog.set_secondary_action_label(__("Use my location"));
			}
			dialog.show();
		});
	},
});

frappe.ui.form.on("Trip Expense Detail", {
	expenses_add: calculate,
	expenses_remove: calculate,
	amount: calculate,
});

function calculate(frm) {
	const total = (frm.doc.expenses || []).reduce((sum, row) => sum + flt(row.amount), 0);
	frm.set_value("total_expense", total);
	frm.set_value("net_trip_margin", flt(frm.doc.freight_amount) - total);
}

function distance(frm) {
	const km = flt(frm.doc.end_odometer) - flt(frm.doc.start_odometer);
	return frm.set_value("distance_km", Math.max(0, km));
}
