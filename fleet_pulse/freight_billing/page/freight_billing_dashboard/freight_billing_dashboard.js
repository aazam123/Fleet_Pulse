frappe.pages["freight-billing-dashboard"].on_page_load = function(wrapper) {
 const page = frappe.ui.make_app_page({parent: wrapper, title: __("Freight Billing"), single_column: true});
 const root = $('<div class="fb-dashboard"></div>').appendTo(page.main);
 let sequence = 0;
 const company = page.add_field({fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", change: () => load()});
 page.set_secondary_action(__("Refresh"), load, "refresh");
 async function load() {
  const token = ++sequence;
  root.attr("aria-busy", "true");
  try {
   const d = await frappe.xcall("fleet_pulse.freight_billing.page.freight_billing_dashboard.freight_billing_dashboard.get_dashboard", {company: company.get_value() || undefined});
   if (token !== sequence) return;
   if (company.get_value() !== d.company) { await company.set_value(d.company); return; }
   render(d);
  } catch (error) {
   if (token === sequence) root.html(`<div class="fb-panel">${frappe.utils.escape_html(__("Unable to load billing data. Check company access and Refresh."))}</div>`);
  } finally { if (token === sequence) root.attr("aria-busy", "false"); }
 }
 function render(d) {
  const e = frappe.utils.escape_html;
  const n = value => value == null ? __("No access") : Number(value).toLocaleString();
  const money = value => format_currency(value, d.currency);
  const url = (slug) => `/app/${slug}?company=${encodeURIComponent(d.company)}`;
  const batch = url("freight-billing-batch");
  const rates = url("freight-rate-card");
  const report = `/app/query-report/Freight%20Billing%20Summary?company=${encodeURIComponent(d.company)}`;
  const states = ["Draft", "Submitted", "Cancelled"];
  root.html(`
   <header class="fb-hero"><div><span class="fb-eyebrow">${e(__("FREIGHT BILLING / REVENUE DESK"))}</span><h1>${e(__("From delivered miles to billing."))}</h1><p>${e(__("Rate cards, POD-ready trips and batch invoices. Connected."))}</p><span class="fb-chip">${e(d.company)} · ${e(d.currency)}</span></div><div class="fb-orbit"><strong>${n(d.billed_trips)}</strong><span>${e(__("Trips in submitted batches"))}</span></div></header>
   <div class="fb-heading"><h2>${e(__("Your billing snapshot"))}</h2><span>${e(__("LIVE DATA · ALL TIME"))}</span></div>
   <section class="fb-cards">${[
    ["blue", "Submitted batch value", money(d.submitted_amount), batch+"&docstatus=1", "Batch base amounts, not paid revenue"],
    ["purple", "Draft batch value", money(d.draft_amount), batch+"&docstatus=0", "Review before submitting"],
    ["teal", "POD-ready trips", n(d.ready_count), null, "Uninvoiced with attached POD"],
    ["amber", "Current rate cards", n(d.rate_count), d.rate_access ? rates : null, "Active and valid today"],
   ].map(([color,label,value,href,hint]) => `<${href?'a':'div'} class="fb-card fb-${color}"${href?` href="${href}"`:''}><span>${e(__(label))}</span><strong>${value}</strong><small>${e(__(hint))}</small></${href?'a':'div'}>`).join("")}</section>
   <section class="fb-counts">${states.map((state,i) => `<a href="${batch}&docstatus=${i}" class="fb-panel"><i class="fb-dot fb-${['amber','teal','purple'][i]}"></i><span>${e(__(state))} ${e(__("batches"))}</span><strong>${n(d.counts[String(i)] || 0)}</strong><b>→</b></a>`).join("")}</section>
   <section class="fb-grid"><article class="fb-panel"><div class="fb-heading"><h3>${e(__("Ready for the billing desk"))}</h3><span class="fb-tag">${n(d.ready_count)} ${e(__("TRIPS"))}</span></div>${d.ready.map(row => `<a class="fb-trip" href="/app/trip-sheet/${encodeURIComponent(row.name)}"><span class="fb-trip-icon">LR</span><div><b>${e(row.lr_number || row.name)}</b><small>${e(row.customer)}</small></div><span>→</span></a>`).join("") || `<p class="fb-empty">${e(__(d.ready_count == null ? "Trip access is required to view billing-ready trips." : "No uninvoiced POD-ready trips yet. Attach the signed POD after delivery."))}</p>`}</article>
   <article class="fb-panel"><h3>${e(__("Quick actions"))}</h3><div class="fb-actions">${d.can_create?`<a href="/app/freight-billing-batch/new?company=${encodeURIComponent(d.company)}">${e(__("New Billing Batch"))}<b>+</b></a>`:''}<a href="${batch}">${e(__("Freight Billing Batches"))}<b>→</b></a>${d.rate_access?`<a href="${rates}">${e(__("Freight Rate Cards"))}<b>→</b></a>`:''}${d.settings_access?`<a href="/app/fleet-pulse-settings">${e(__("Billing Settings"))}<b>→</b></a>`:''}</div></article></section>
   <section class="fb-panel" style="margin-bottom:18px"><a href="${report}">${e(__("Freight Billing Summary"))} →</a><p>${e(__("Review batch totals, customer billing and invoice references."))}</p></section>
   <section class="fb-setup"><div><span class="fb-eyebrow">${e(__("BILLING READINESS"))}</span><h3>${e(__(d.batch_mode ? "Batch billing mode enabled" : "Individual POD invoicing mode"))}</h3><p>${e(__(d.batch_mode ? "Receive POD, collect eligible trips, then submit one batch invoice." : "Enable Use Freight Billing Batches in Settings to stop individual POD invoices."))}</p></div><span class="fb-chip">${e(__("Service Item"))}: ${e(d.service_item || __("Not configured"))}</span></section>
   <section class="fb-panel"><div class="fb-heading"><h3>${e(__("Recent billing batches"))}</h3><a href="${batch}">${e(__("View all"))} →</a></div><div class="fb-table"><table><thead><tr>${["Batch", "Customer", "Date", "Trips", "Amount", "Status", "Invoice"].map(label=>`<th>${e(__(label))}</th>`).join("")}</tr></thead><tbody>${d.recent.map(row=>`<tr><td><a href="/app/freight-billing-batch/${encodeURIComponent(row.name)}">${e(row.name)}</a></td><td>${e(row.customer)}</td><td>${e(frappe.datetime.str_to_user(row.posting_date))}</td><td>${n(row.total_trips)}</td><td>${money(row.total_billing_amount)}</td><td><span class="fb-tag">${e(__(states[row.docstatus]))}</span></td><td>${row.sales_invoice?e(row.sales_invoice):'—'}</td></tr>`).join("") || `<tr><td colspan="7" class="fb-empty">${e(__("Create your first billing batch to see activity here."))}</td></tr>`}</tbody></table></div></section>
   <footer class="fb-footer">${e(__("Submitted batch values are not invoice payment or receivable balances. All figures respect your record access."))}</footer>
  `);
 }
 wrapper.fb_refresh = load;
};
frappe.pages["freight-billing-dashboard"].on_page_show = wrapper => wrapper.fb_refresh?.();
