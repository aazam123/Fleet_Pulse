frappe.ui.form.on("Breakdown Ticket", {
	setup(frm) {
		frm.set_query("vehicle", () => ({ filters: { status: ["in", ["Available", "In Transit"]] } }));
	},
	async vehicle(frm) {
		const vehicle = frm.doc.vehicle;
		if (!vehicle) return;
		const { message } = await frappe.db.get_value("Fleet Vehicle", vehicle, ["current_odometer", "last_location"]);
		if (frm.doc.vehicle !== vehicle || !message) return;
		await frm.set_value({ odometer: message.current_odometer, location: message.last_location });
	},
	refresh(frm) {
		if (frm.doc.docstatus !== 1 || frm.doc.maintenance_log) return;
		if (frm.doc.status === "Open" && frm.perm[0].write) {
			frm.add_custom_button(__("Start Repair"), async () => {
				await frm.call("start_repair");
				await frm.reload_doc();
			});
		}
		if (frappe.model.can_create("Vehicle Maintenance Log")) {
			frm.add_custom_button(__("Record Repair"), () => frappe.new_doc("Vehicle Maintenance Log", {
				vehicle: frm.doc.vehicle,
				maintenance_type: "Breakdown Repair",
				breakdown_ticket: frm.doc.name,
			}));
		}
	},
});
