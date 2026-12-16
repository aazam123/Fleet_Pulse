frappe.ui.form.on("Fleet Vehicle", {
	setup(frm) {
		frm.set_query("assigned_driver", () => ({ filters: { company: frm.doc.company, status: "Active" } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		for (const doctype of ["Vehicle Service Schedule", "Vehicle Maintenance Log", "Breakdown Ticket"]) {
			if (frappe.model.can_create(doctype)) {
				frm.add_custom_button(__(doctype), () => frappe.new_doc(doctype, {
					vehicle: frm.doc.name, company: frm.doc.company,
				}), __("Workshop"));
			}
		}
	},
});
