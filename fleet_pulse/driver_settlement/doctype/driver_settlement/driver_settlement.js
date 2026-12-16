frappe.ui.form.on("Driver Settlement", {
	setup(frm) {
		frm.set_query("driver", () => ({filters: frm.doc.company ? {company: frm.doc.company} : {}}));
		frm.set_query("trip_sheet", "trips", () => ({filters: trip_filters(frm)}));
		frm.set_query("expense_account", () => ({filters: {company: frm.doc.company, is_group: 0, disabled: 0, root_type: "Expense"}}));
		frm.set_query("payment_account", () => ({filters: {company: frm.doc.company, is_group: 0, disabled: 0, account_type: ["in", ["Cash", "Bank"]]}}));
	},
	refresh(frm) {
		if (!frm.doc.docstatus && frm.doc.driver) {
			frm.add_custom_button(__("Fetch Driver Trips"), () => frm.trigger("fetch_driver_trips"));
		}
	},
	async driver(frm) {
		frm.clear_custom_buttons();
		frm.trigger("refresh");
		if (!frm.doc.docstatus && frm.doc.driver && !(frm.doc.trips || []).length) {
			await frm.trigger("fetch_driver_trips");
		}
	},
	async fetch_driver_trips(frm) {
		if (frm.doc.docstatus) return;
		if (!frm.doc.driver) return frappe.msgprint(__("Please select a Driver first."));
		const doc = frm.doc;
		const filters = trip_filters(frm);
		const signature = JSON.stringify(filters);
		const trips = await frappe.db.get_list("Trip Sheet", {
			filters,
			fields: ["name", "lr_number", "vehicle", "advance_given"],
			order_by: "arrival_datetime asc, name asc",
			limit_page_length: 0,
		});
		if (frm.doc !== doc || doc.docstatus || JSON.stringify(trip_filters(frm)) !== signature) return;
		const existing = new Set((doc.trips || []).map(row => row.trip_sheet).filter(Boolean));
		let added = 0;
		for (const trip of trips) {
			if (existing.has(trip.name)) continue;
			frm.add_child("trips", {
				trip_sheet: trip.name,
				lr_number: trip.lr_number,
				vehicle: trip.vehicle,
				trip_advance: flt(trip.advance_given),
				driver_expense: 0,
			});
			existing.add(trip.name);
			added++;
		}
		if (added) {
			frm.dirty();
			await frm.trigger("calculate_settlement_totals");
		}
		frappe.show_alert({message: added ? __("{0} Trip Sheet(s) fetched.", [added]) : __("No additional submitted trips found for this selection."), indicator: added ? "green" : "orange"});
	},
	calculate_settlement_totals: calculate,
});

function trip_filters(frm) {
	const filters = {docstatus: 1, driver: frm.doc.driver || ""};
	if (frm.doc.company) filters.company = frm.doc.company;
	const start = frm.doc.from_date;
	const end = frm.doc.to_date;
	if (start && end) {
		filters.arrival_datetime = ["between", [start, end]];
	} else if (start) {
		filters.arrival_datetime = [">=", `${start} 00:00:00`];
	} else if (end) {
		filters.arrival_datetime = ["<", `${frappe.datetime.add_days(end, 1)} 00:00:00`];
	}
	return filters;
}

frappe.ui.form.on("Driver Settlement Trip", {
	driver_expense: calculate,
	trip_advance: calculate,
	trips_add: calculate,
	trips_remove: calculate,
	async trip_sheet(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.trip_sheet) {
			await frappe.model.set_value(cdt, cdn, {lr_number: "", vehicle: "", trip_advance: 0});
			return calculate(frm);
		}
		const selected = row.trip_sheet;
		const doc = frm.doc;
		const {message} = await frappe.db.get_value("Trip Sheet", selected, ["lr_number", "vehicle", "advance_given"]);
		if (frm.doc !== doc || row.trip_sheet !== selected || !(doc.trips || []).includes(row)) return;
		await frappe.model.set_value(cdt, cdn, {lr_number: message.lr_number || "", vehicle: message.vehicle || "", trip_advance: flt(message.advance_given)});
		return calculate(frm);
	},
});

function calculate(frm) {
	if (frm.doc.docstatus) return;
	const money_precision = precision("net_payable_to_driver", frm.doc);
	let advance = 0, expense = 0;
	for (const row of frm.doc.trips || []) {
		const adv = flt(row.trip_advance, money_precision);
		const exp = flt(row.driver_expense, money_precision);
		row.settlement_amount = flt(exp - adv, money_precision);
		advance += adv;
		expense += exp;
	}
	const net = flt(expense - advance, money_precision);
	frm.refresh_field("trips");
	return frm.set_value({
		total_trip_advance: flt(advance, money_precision),
		total_driver_expense: flt(expense, money_precision),
		net_payable_to_driver: net,
		settlement_mode: net > 0 ? "Payable to Driver" : net < 0 ? "Recovery from Driver" : "Settled / Zero",
	});
}
