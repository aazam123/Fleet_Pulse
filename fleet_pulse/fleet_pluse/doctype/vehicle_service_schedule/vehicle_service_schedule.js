frappe.ui.form.on("Vehicle Service Schedule", {
	setup(frm) {
		frm.set_query("vehicle", () => ({ filters: { status: ["!=", "Inactive"] } }));
	},
	refresh(frm) {
		if (frm.is_new() || frm.doc.disabled || !frappe.model.can_create("Vehicle Maintenance Log")) return;
		frm.add_custom_button(__("Record Service"), () => frappe.new_doc("Vehicle Maintenance Log", {
			vehicle: frm.doc.vehicle,
			maintenance_type: "Preventive Service",
			service_schedule: frm.doc.name,
		}));
	},
});
