frappe.ui.form.on("Vehicle Maintenance Log", {
	setup(frm) {
		frm.set_query("service_schedule", () => ({ filters: { vehicle: frm.doc.vehicle, disabled: 0 } }));
		frm.set_query("breakdown_ticket", () => ({
			filters: { vehicle: frm.doc.vehicle, docstatus: 1, status: ["in", ["Open", "Under Repair"]] },
		}));
		frm.set_query("item_code", "spares_used", () => ({ filters: { is_stock_item: 1, disabled: 0 } }));
		frm.set_query("warehouse", "spares_used", () => ({
			filters: { company: frm.doc.company, is_group: 0, disabled: 0 },
		}));
	},
	async vehicle(frm) {
		const vehicle = frm.doc.vehicle;
		if (!vehicle) return;
		const { message } = await frappe.db.get_value("Fleet Vehicle", vehicle, ["current_odometer", "company"]);
		if (frm.doc.vehicle === vehicle && message) {
			await frm.set_value({ odometer_at_service: message.current_odometer, company: message.company });
		}
	},
	maintenance_type(frm) {
		if (frm.doc.maintenance_type !== "Preventive Service") frm.set_value("service_schedule", null);
		if (frm.doc.maintenance_type !== "Breakdown Repair") frm.set_value("breakdown_ticket", null);
	},
	labor_cost: calculate_cost,
});

frappe.ui.form.on("Maintenance Spare Item", {
	qty: calculate_cost,
	rate: calculate_cost,
	spares_used_remove: calculate_cost,
});

function calculate_cost(frm) {
	let total = flt(frm.doc.labor_cost);
	for (const row of frm.doc.spares_used || []) {
		row.amount = flt(flt(row.qty) * flt(row.rate), precision("amount", row));
		total += row.amount;
	}
	frm.refresh_field("spares_used");
	return frm.set_value("total_cost", flt(total, precision("total_cost", frm.doc)));
}
