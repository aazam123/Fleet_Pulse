frappe.ui.form.on("Tyre Asset", {
	setup(frm) {
		frm.set_query("current_vehicle", () => ({ filters: { status: ["!=", "Inactive"] } }));
	},
	status(frm) {
		if (frm.doc.status !== "Mounted") {
			return frm.set_value({ current_vehicle: null, axle_position: null });
		}
	},
	current_vehicle(frm) {
		if (frm.doc.current_vehicle && frm.doc.status === "In Stock") {
			return frm.set_value("status", "Mounted");
		}
	},
	refresh(frm) {
		if (frm.doc.expected_life_km && frm.doc.km_since_retread >= frm.doc.expected_life_km) {
			frm.dashboard.add_comment(__("Expected tyre life reached. Inspect before further use."), "orange", true);
		}
		if (frm.is_new() || frm.is_dirty() || !frm.perm[0].write || frm.doc.status === "Scrapped") return;
		const call = (method, args) => frappe.call({
			method: `fleet_pulse.tyre_&_compliance.doctype.tyre_asset.tyre_asset.${method}`,
			args: { tyre: frm.doc.name, ...args },
			freeze: true,
			callback: () => frm.reload_doc(),
		});
		const change_status = async (status) => {
			await frm.set_value("status", status);
			await frm.save();
		};
		if (frm.doc.status === "Mounted") {
			frm.add_custom_button(__("Unmount"), () => change_status("In Stock"));
		} else {
			frm.add_custom_button(__("Mount"), () => frappe.prompt([
				{ fieldname: "vehicle", fieldtype: "Link", label: __("Vehicle"), options: "Fleet Vehicle", reqd: 1,
					get_query: () => ({ filters: { status: ["!=", "Inactive"] } }) },
				{ fieldname: "axle_position", fieldtype: "Data", label: __("Axle Position"), reqd: 1 },
			], (values) => call("mount_tyre", values), __("Mount Tyre"), __("Mount")));
		}
		if (frm.doc.status === "Retreading") {
			frm.add_custom_button(__("Complete Retread"), () => change_status("In Stock"));
		} else {
			frm.add_custom_button(__("Send for Retread"), () => call("send_for_retread", {}));
		}
		frm.add_custom_button(__("Scrap"), () => frappe.confirm(
			__("Scrap this tyre permanently?"), () => change_status("Scrapped")
		));
	},
});
