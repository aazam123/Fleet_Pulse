frappe.pages["driver-settlement-dashboard"].on_page_load = function(wrapper) {
	const page = frappe.ui.make_app_page({parent: wrapper, title: __("Driver Settlement"), single_column: true});
	const root = $('<div class="ds-dashboard"></div>').appendTo(page.main);
	let sequence = 0;
	const company = page.add_field({fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", change: () => load()});
	page.set_secondary_action(__("Refresh"), load, "refresh");
	async function load() {
		const token = ++sequence;
		root.attr("aria-busy", "true");
		try {
			const data = await frappe.xcall("fleet_pulse.driver_settlement.page.driver_settlement_dashboard.driver_settlement_dashboard.get_dashboard", {company: company.get_value() || undefined});
			if (token !== sequence) return;
			if (company.get_value() !== data.company) {
				await company.set_value(data.company);
				return;
			}
			render(data);
		} catch (error) {
			if (token === sequence) root.html(`<div class="ds-panel">${frappe.utils.escape_html(__("Unable to load dashboard. Check company access and click Refresh."))}</div>`);
		} finally {
			if (token === sequence) root.attr("aria-busy", "false");
		}
	}
	function render(d) {
		const e = frappe.utils.escape_html;
		const money = value => format_currency(value, d.currency);
		const report = `/app/query-report/Driver%20Settlement%20Summary?company=${encodeURIComponent(d.company)}`;
		const list = `/app/driver-settlement?company=${encodeURIComponent(d.company)}`;
		const states = ["Draft", "Submitted", "Cancelled"];
		root.html(`
			<header class="ds-hero"><div><span class="ds-eyebrow">${e(__("DRIVER SETTLEMENT / FINANCE DESK"))}</span><h1>${e(__("Every trip. Every balance."))}</h1><p>${e(__("Advances, expenses and driver balances — one clear view."))}</p><span class="ds-company">${e(d.company)} · ${e(d.currency)}</span></div><div class="ds-hero-stat"><strong>${d.drivers}</strong><span>${e(__("Drivers with submitted settlements"))}</span></div></header>
			<div class="ds-heading"><h2>${e(__("Settlement overview"))}</h2><span>${e(__("Submitted settlements · all time"))}</span></div>
			<section class="ds-cards">${d.summary.map((s,i) => `<a class="ds-card ds-tone-${i}" href="${report}"><span>${e(s.label)}</span><strong>${money(s.value)}</strong><small>${e(__("View driver summary"))} →</small></a>`).join("")}</section>
			<section class="ds-counts">${states.map((state,i) => `<a class="ds-panel" href="${list}&docstatus=${i}"><span>${e(__(state))}</span><strong>${Number(d.counts[String(i)] || 0)}</strong><small>${e(__("Open settlements"))} →</small></a>`).join("")}</section>
			<section class="ds-grid"><article class="ds-panel"><div class="ds-heading"><h3>${e(__("Driver balance watch"))}</h3><a href="${report}">${e(__("Summary Report"))} →</a></div><p class="ds-note">${e(__("Net balance per driver across submitted settlements. Not a payment-ledger outstanding balance."))}</p>${d.balances.map(row => `<div class="ds-balance"><div><b>${e(row.name)}</b><small>${e(__(row.mode))}</small></div><strong class="${row.amount < 0 ? 'ds-green' : 'ds-purple'}">${money(row.amount)}</strong></div>`).join("") || `<p class="ds-empty">${e(__("No submitted settlements yet."))}</p>`}</article><article class="ds-panel"><h3>${e(__("Quick actions"))}</h3><div class="ds-actions">${d.can_create ? `<a href="/app/driver-settlement/new?company=${encodeURIComponent(d.company)}">${e(__("New Driver Settlement"))}<b>+</b></a>` : ''}<a href="${list}">${e(__("Driver Settlement List"))}<b>→</b></a><a href="${report}">${e(__("Driver Settlement Summary"))}<b>→</b></a></div><div class="ds-tip"><b>${e(__("How settlement works"))}</b><p>${e(__("Driver expense − trip advance = net payable or recovery. Submit to create a draft voucher when accounts are configured."))}</p></div></article></section>
			<section class="ds-panel"><div class="ds-heading"><h3>${e(__("Recent settlements"))}</h3><a href="${list}">${e(__("View all"))} →</a></div><div class="ds-table"><table><thead><tr>${["Settlement", "Driver", "Posting Date", "Status", "Net Balance"].map(label => `<th>${e(__(label))}</th>`).join("")}</tr></thead><tbody>${d.recent.map(row => `<tr><td><a href="/app/driver-settlement/${encodeURIComponent(row.name)}">${e(row.name)}</a></td><td>${e(row.driver)}</td><td>${e(frappe.datetime.str_to_user(row.posting_date))}</td><td><span class="ds-badge ds-status-${row.docstatus}">${e(__(states[row.docstatus]))}</span></td><td>${money(row.net_payable_to_driver)}</td></tr>`).join("") || `<tr><td colspan="5" class="ds-empty">${e(__("Your settlements will appear here."))}</td></tr>`}</tbody></table></div></section>
			<footer class="ds-footer">${e(__("Live records · selected company · your access permissions"))}</footer>
		`);
	}
	wrapper.ds_refresh = load;
};
frappe.pages["driver-settlement-dashboard"].on_page_show = wrapper => wrapper.ds_refresh?.();
