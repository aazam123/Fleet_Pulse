frappe.pages["fleet-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({parent: wrapper, title: __("Fleet Pluse"), single_column: true});
	const root = $('<div class="fp-dashboard"></div>').appendTo(page.main);
	let request = 0;
	const company = page.add_field({fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", change: () => load()});
	page.set_secondary_action(__("Refresh"), () => load(), "refresh");
	async function load() {
		const token = ++request;
		root.attr("aria-busy", "true");
		try {
			const d = await frappe.xcall("fleet_pulse.fleet_pluse.page.fleet_dashboard.fleet_dashboard.get_dashboard", {company: company.get_value()});
			if (token !== request) return;
			if (!company.get_value()) company.set_value(d.company);
			render(d);
		} catch (error) {
			if (token === request) root.empty().append($('<div class="fp-panel"></div>').text(__("Dashboard could not load. Check your permissions and try Refresh.")));
		} finally {
			if (token === request) root.attr("aria-busy", "false");
		}
	}
	function render(d) {
		const e = frappe.utils.escape_html;
		const number = (v) => v == null ? __("No access") : Number(v).toLocaleString();
		const money = (v) => v == null ? __("No access") : format_currency(v, d.currency);
		const route = (dt) => `/app/${frappe.router.slug(dt)}`;
		const stateColor = {"Available": "mint", "In Transit": "blue", "Under Maintenance": "amber", "Inactive": "slate", "Scheduled": "violet", "Delivered": "mint", "POD Received": "mint"};
		root.html(`
			<section class="fp-hero"><div class="fp-orbit"></div><div class="fp-hero-copy"><span class="fp-eyebrow">${e(__("FLEET & LOGISTICS CONTROL CENTER"))}</span><h1>${e(__("Every mile. Under control."))}</h1><p>${e(__("Your fleet, dispatch and operations — connected in one place."))}</p><span class="fp-company">${e(d.company)} <span>·</span> ${e(frappe.datetime.str_to_user(frappe.datetime.get_today()))}</span></div><div class="fp-hero-stat"><span class="fp-live"><i></i>${e(__("LIVE OPERATIONS"))}</span><strong>${number(d.vehicles)}</strong><span>${e(__("vehicles in your fleet"))}</span></div></section>
			<div class="fp-heading"><h2>${e(__("Dispatch"))}</h2><span class="fp-period">${e(d.company)}</span></div>
			<section class="fp-kpis" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))">${d.dispatch.map((row,i)=>`<a class="fp-kpi fp-${i ? 'violet':'blue'}" href="${route(row.doctype)}?company=${encodeURIComponent(d.company)}"><span class="fp-kpi-top">${e(__(row.doctype))}<b>↗</b></span><strong>${number(row.count)}</strong><small>${e(__("All records · selected company"))}</small></a>`).join("")}</section>
			<div class="fp-heading"><div><h2>${e(__("Operations at a glance"))}</h2><p>${e(__("Fleet totals and month-to-date spending"))}</p></div><span class="fp-period">${e(__("THIS MONTH"))}</span></div>
			<section class="fp-kpis">${[
				["blue", "In Transit", number(d.active_trips), "Active on the road", "↗", "Trip Sheet"],
				["violet", "Scheduled", number(d.scheduled_trips), "Trips ready for dispatch", "◷", "Trip Sheet"],
				["mint", "Available Vehicles", number(d.statuses.Available || 0), "Ready for the next journey", "◇", "Fleet Vehicle"],
				["amber", "Fuel Spend", money(d.fuel_cost), `${number(d.fuel_liters)} L · month to date`, "◈", "Fuel Log"],
			].map(([color,title,value,hint,icon,dt])=>`<a class="fp-kpi fp-${color}" href="${route(dt)}"><span class="fp-kpi-top">${e(__(title))}<b>${icon}</b></span><strong>${value}</strong><small>${e(__(hint))}</small></a>`).join("")}</section>
			<section class="fp-grid"><div class="fp-panel"><div class="fp-panel-title"><h3>${e(__("Fleet health"))}</h3><span class="fp-tag">${number(d.vehicles)} ${e(__("vehicles"))}</span></div><div class="fp-health">${Object.entries(d.statuses).map(([status,count])=>`<div class="fp-health-row"><span><i class="fp-dot fp-${stateColor[status] || "slate"}"></i>${e(__(status))}</span><b>${count}</b><div class="fp-track"><div class="fp-bar fp-${stateColor[status] || "slate"}" style="width:${d.vehicles ? count/d.vehicles*100 : 0}%"></div></div></div>`).join("") || `<p class="fp-empty">${e(__("Add your first Fleet Vehicle to get started."))}</p>`}</div><div class="fp-bottom-stat"><span>${e(__("Delivered trips · all time"))}</span><strong>${number(d.delivered_trips)}</strong></div></div>
			<div class="fp-panel fp-trips"><div class="fp-panel-title"><div><h3>${e(__("Dispatch board"))}</h3><p>${e(__("Latest trips and their progress"))}</p></div>${d.can_read_trips ? `<a href="${route("Trip Sheet")}">${e(__("View all"))} →</a>` : ""}</div><div class="fp-table-scroll"><table class="fp-table"><thead><tr><th>${e(__("Trip / Customer"))}</th><th>${e(__("Vehicle"))}</th><th>${e(__("Status"))}</th></tr></thead><tbody>${d.trips.map(t=>`<tr><td><a href="${route("Trip Sheet")}/${encodeURIComponent(t.name)}">${e(t.name)}</a><small>${e(t.customer || "")}</small></td><td>${e(t.vehicle)}</td><td><span class="fp-badge fp-${stateColor[t.status] || "slate"}">${e(__(t.status))}</span></td></tr>`).join("") || `<tr><td colspan="3" class="fp-empty">${e(__(d.can_read_trips ? "No trips yet. Create a booking to begin." : "Trip access is not enabled for your user."))}</td></tr>`}</tbody></table></div></div></section>
			<section class="fp-grid fp-lower"><div class="fp-panel"><div class="fp-panel-title"><h3>${e(__("Document watch"))}</h3><span class="fp-tag fp-amber">${e(__("Expiry alerts"))}</span></div>${d.alerts.map(a=>`<a class="fp-alert" href="${route("Fleet Vehicle")}/${encodeURIComponent(a.vehicle)}"><span class="fp-alert-icon">!</span><span><b>${e(a.vehicle)}</b><small>${e(a.document)} · ${e(a.date)}</small></span><span class="fp-badge fp-${a.expired ? "rose" : "amber"}">${e(__(a.expired ? "Expired" : "Due soon"))}</span></a>`).join("") || `<div class="fp-clear"><span>✓</span><div><b>${e(__("All clear. Keep rolling."))}</b><p>${e(__("No vehicle documents need attention within the configured alert window."))}</p></div></div>`}</div><div class="fp-panel fp-actions"><div class="fp-panel-title"><h3>${e(__("Quick access"))}</h3><span>↗</span></div><div class="fp-action-grid">${d.links.map((dt,i)=>`<a class="fp-action" href="${route(dt)}"><span class="fp-action-icon fp-${["blue","violet","mint","amber","rose","slate"][i]}">${["↗","▤","◇","◈","⚙","◎"][i]}</span>${e(__(dt))}<b>→</b></a>`).join("")}</div></div></section>
			<section class="fp-grid fp-lower">${Object.entries(d.groups).map(([title,links],index,groups)=>`<article class="fp-panel"${index === groups.length - 1 && groups.length % 2 ? ' style="grid-column:1 / -1"' : ''}><div class="fp-panel-title"><h3>${e(__(title))}</h3><span>↗</span></div><div class="fp-action-grid">${links.map((link,i)=>`<a class="fp-action" href="${e(link.url)}"><span class="fp-action-icon fp-${['blue','violet','mint','amber'][i%4]}">↗</span>${e(__(link.label))}<b>→</b></a>`).join("") || `<p>${e(__("Access restricted"))}</p>`}</div></article>`).join("")}</section>
			<footer class="fp-footer"><span>Fleet Pluse <span>•</span> ${e(__("Built for the road ahead"))}</span><span>${e(__("Last updated"))} ${e(new Date().toLocaleTimeString())}</span></footer>
		`);
	}
	wrapper.fp_refresh = load;
};
frappe.pages["fleet-dashboard"].on_page_show = function(wrapper) { wrapper.fp_refresh?.(); };
