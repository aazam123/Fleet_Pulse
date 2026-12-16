frappe.ui.form.on("Freight Booking", {
	refresh(frm) {
		const { docstatus, status, name, customer, company, freight_amount } = frm.doc;
		if (docstatus === 1 && status === "Confirmed" && frappe.model.can_create("Trip Sheet")) {
			frm.add_custom_button(__("Trip Sheet"), () => {
				frappe.new_doc("Trip Sheet", { booking: name, customer, company, freight_amount });
			}, __("Create"));
		}
	},
	route: suggest_freight,
	weight_ton: suggest_freight,
});

async function suggest_freight(frm) {
	const doc = frm.doc;
	const { route, weight_ton } = doc;
	const quote = route
		? await frappe.xcall(
				"fleet_pulse.fleet_pluse.doctype.transport_route.transport_route.get_route_suggestion",
				{ route, weight_ton: flt(weight_ton) }
			)
		: { standard_distance_km: 0, billing_basis: "", base_rate: 0, suggested_freight: 0 };
	if (frm.doc !== doc || doc.route !== route || doc.weight_ton !== weight_ton || doc.docstatus) return;
	quote.suggested_freight = flt(quote.suggested_freight, precision("freight_amount", doc));
	if (!flt(doc.freight_amount) || flt(doc.freight_amount) === flt(doc.suggested_freight)) {
		quote.freight_amount = quote.suggested_freight;
	}
	return frm.set_value(quote);
}
