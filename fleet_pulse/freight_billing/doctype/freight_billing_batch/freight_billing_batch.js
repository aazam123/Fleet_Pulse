frappe.ui.form.on("Freight Billing Batch", {
	setup(frm) {
		// Show only submitted, POD-verified Trip Sheets for the selected customer
		frm.set_query("trip_sheet", "items", () => {
			let filters = {
				docstatus: 1,
				pod_attached: 1,
			};
			if (frm.doc.customer) {
				filters.customer = frm.doc.customer;
			}
			return { filters };
		});
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.customer) {
			frm.add_custom_button(__("Fetch POD Trips"), () => {
				frm.trigger("fetch_pod_verified_trips");
			});
		}
	},

	customer(frm) {
		frm.trigger("refresh");
		if (frm.doc.customer && (!frm.doc.items || frm.doc.items.length === 0)) {
			frm.trigger("fetch_pod_verified_trips");
		}
	},

	async fetch_pod_verified_trips(frm) {
		if (!frm.doc.customer) {
			frappe.msgprint(__("Please select a Customer first."));
			return;
		}

		let filters = {
			customer: frm.doc.customer,
			docstatus: 1,
			pod_attached: 1,
		};

		if (frm.doc.from_date && frm.doc.to_date) {
			filters.posting_date = ["between", [frm.doc.from_date, frm.doc.to_date]];
		} else if (frm.doc.from_date) {
			filters.posting_date = [">=", frm.doc.from_date];
		} else if (frm.doc.to_date) {
			filters.posting_date = ["<=", frm.doc.to_date];
		}

		let trips = [];
		try {
			trips = await frappe.db.get_list("Trip Sheet", {
				filters,
				fields: [
					"name",
					"booking",
					"vehicle",
					"lr_number",
					"distance_km",
					"freight_amount",
				],
				order_by: "creation asc",
				limit: 100,
			});
		} catch (e) {
			// Fallback if Trip Sheet does not use posting_date
			trips = await frappe.db.get_list("Trip Sheet", {
				filters: {
					customer: frm.doc.customer,
					docstatus: 1,
					pod_attached: 1,
				},
				fields: [
					"name",
					"booking",
					"vehicle",
					"lr_number",
					"distance_km",
					"freight_amount",
				],
				order_by: "creation asc",
				limit: 100,
			});
		}

		if (!trips || trips.length === 0) {
			frappe.show_alert({
				message: __("No POD-verified submitted Trip Sheets found for Customer {0}.", [
					frm.doc.customer,
				]),
				indicator: "orange",
			});
			return;
		}

		const existing_trips = new Set(
			(frm.doc.items || []).map((row) => row.trip_sheet).filter(Boolean)
		);

		let added_count = 0;
		for (const t of trips) {
			if (existing_trips.has(t.name)) continue;

			let row = frm.add_child("items");
			row.trip_sheet = t.name;
			row.lr_number = t.lr_number || "";
			row.vehicle = t.vehicle || "";
			row.distance_km = flt(t.distance_km, 2);
			row.weight_tons = 0;
			row.billed_amount = await calculate_trip_rate(frm, t, row);
			existing_trips.add(t.name);
			added_count += 1;
		}

		frm.refresh_field("items");
		frm.trigger("calculate_billing_totals");

		frappe.show_alert({
			message: __("{0} POD-verified Trip Sheet(s) fetched.", [added_count]),
			indicator: "green",
		});
	},

	calculate_billing_totals(frm) {
		let total_amount = 0;
		let trip_count = 0;

		(frm.doc.items || []).forEach((row) => {
			if (row.trip_sheet) {
				trip_count += 1;
			}
			row.billed_amount = flt(row.billed_amount, 2);
			total_amount += row.billed_amount;
		});

		frm.set_value("total_trips", trip_count);
		frm.set_value("total_billing_amount", flt(total_amount, 2));
		frm.refresh_field("items");
	},
});

frappe.ui.form.on("Freight Billing Item", {
	async trip_sheet(frm, cdt, cdn) {
		let row = locals[cdt][cdn];
		if (!row.trip_sheet) {
			frappe.model.set_value(cdt, cdn, "lr_number", "");
			frappe.model.set_value(cdt, cdn, "vehicle", "");
			frappe.model.set_value(cdt, cdn, "distance_km", 0);
			frappe.model.set_value(cdt, cdn, "billed_amount", 0);
			frm.trigger("calculate_billing_totals");
			return;
		}

		let res = await frappe.db.get_value("Trip Sheet", row.trip_sheet, [
			"name",
			"booking",
			"vehicle",
			"lr_number",
			"distance_km",
			"freight_amount",
			"pod_attached",
		]);

		let trip = res && res.message;
		if (!trip) return;

		if (!trip.pod_attached) {
			frappe.msgprint({
				title: __("POD Missing"),
				message: __("Proof of Delivery (POD) is not attached on Trip Sheet {0}.", [
					row.trip_sheet,
				]),
				indicator: "red",
			});
		}

		let dist = flt(trip.distance_km, 2);
		let amount = await calculate_trip_rate(frm, trip, {
			distance_km: dist,
			weight_tons: row.weight_tons,
		});

		frappe.model.set_value(cdt, cdn, "lr_number", trip.lr_number || "");
		frappe.model.set_value(cdt, cdn, "vehicle", trip.vehicle || "");
		frappe.model.set_value(cdt, cdn, "distance_km", dist);
		frappe.model.set_value(cdt, cdn, "billed_amount", flt(amount, 2));
		frm.trigger("calculate_billing_totals");
	},

	billed_amount(frm) {
		frm.trigger("calculate_billing_totals");
	},

	weight_tons(frm) {
		frm.trigger("calculate_billing_totals");
	},

	items_remove(frm) {
		frm.trigger("calculate_billing_totals");
	},
});

async function calculate_trip_rate(frm, trip, row_vals) {
	let route = null;
	let vehicle_type = null;

	if (trip.booking) {
		let b = await frappe.db.get_value("Freight Booking", trip.booking, "route");
		route = b && b.message && b.message.route;
	}
	if (trip.vehicle) {
		let v = await frappe.db.get_value("Fleet Vehicle", trip.vehicle, "vehicle_type");
		vehicle_type = v && v.message && v.message.vehicle_type;
	}

	if (frm.doc.customer && route && vehicle_type) {
		let ref_date = frm.doc.posting_date || frappe.datetime.get_today();
		let cards = await frappe.db.get_list("Freight Rate Card", {
			filters: {
				customer: frm.doc.customer,
				route: route,
				vehicle_type: vehicle_type,
				is_active: 1,
				valid_from: ["<=", ref_date],
			},
			fields: ["billing_basis", "rate", "valid_to"],
			order_by: "valid_from desc",
			limit: 5,
		});

		for (const rc of cards || []) {
			if (rc.valid_to && rc.valid_to < ref_date) continue;

			let rate = flt(rc.rate);
			if (rc.billing_basis === "Fixed Trip") {
				return flt(rate, 2);
			} else if (rc.billing_basis === "Per KM") {
				return flt(flt(row_vals.distance_km) * rate, 2);
			} else if (rc.billing_basis === "Per Ton" && flt(row_vals.weight_tons) > 0) {
				return flt(flt(row_vals.weight_tons) * rate, 2);
			}
		}
	}

	return flt(trip.freight_amount, 2);
}