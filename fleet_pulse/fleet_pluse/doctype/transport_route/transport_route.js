frappe.ui.form.on("Transport Route", {
	origin_city: suggest_route_name,
	destination_city: suggest_route_name,
	validate: suggest_route_name,
});

function suggest_route_name(frm) {
	const { origin_city, destination_city, route_name } = frm.doc;
	if (route_name?.trim() && route_name !== frm.doc.__suggested_route_name) return;
	const origin = origin_city?.trim();
	const destination = destination_city?.trim();
	if (origin && destination) {
		frm.doc.__suggested_route_name = `${origin} - ${destination}`;
		return frm.set_value("route_name", frm.doc.__suggested_route_name);
	}
}
