frappe.ui.form.on("Fuel Log", {
	setup(frm) {
		frm.set_query("trip_sheet", () => {
			const filters = { status: ["in", ["In Transit", "Delivered", "POD Received"]] };
			if (frm.doc.vehicle) filters.vehicle = frm.doc.vehicle;
			if (frm.doc.company) filters.company = frm.doc.company;
			return { filters };
		});
	},
	liters: update_fuel_amount,
	rate_per_liter: update_fuel_amount,
});

function update_fuel_amount(frm) {
	const total = flt(frm.doc.liters) * flt(frm.doc.rate_per_liter);
	return frm.set_value("total_amount", flt(total, precision("total_amount", frm.doc)));
}
