frappe.pages["tyre-compliance-dashboard"].on_page_load = function(wrapper) {
 const page = frappe.ui.make_app_page({parent: wrapper, title: __("Tyre & Compliance"), single_column: true});
 const root = $('<div class="tc-dashboard"></div>').appendTo(page.main);
 let sequence = 0;
 page.set_secondary_action(__("Refresh"), load, "refresh");
 async function load() {
  const token = ++sequence;
  root.attr("aria-busy", "true");
  try {
   const data = await frappe.xcall("fleet_pulse.tyre_&_compliance.page.tyre_compliance_dashboard.tyre_compliance_dashboard.get_dashboard");
   if (token === sequence) render(data);
  } catch (error) {
   if (token === sequence) root.html(`<div class="tc-panel">${frappe.utils.escape_html(__("Unable to load dashboard. Check access and click Refresh."))}</div>`);
  } finally { if (token === sequence) root.attr("aria-busy", "false"); }
 }
 function render(d) {
  const e = frappe.utils.escape_html;
  const n = value => value == null ? __("No access") : Number(value).toLocaleString();
  const url = dt => `/app/${frappe.router.slug(dt)}`;
  const colors = {Mounted: "green", "In Stock": "blue", Retreading: "purple", Scrapped: "rose", Approved: "green", "Pending Approval": "amber", Draft: "blue", Cancelled: "rose", Rejected: "rose"};
  root.html(`
   <header class="tc-hero"><div class="tc-hero-art" aria-hidden="true"><div class="tc-wheel"><i></i></div><div class="tc-wheel tc-wheel-small"><i></i></div></div><div class="tc-hero-copy"><span class="tc-eyebrow">${e(__("TYRE & COMPLIANCE / OPERATIONS HUB"))}</span><h1>${e(__("Road ready. Worry free."))}</h1><p>${e(__("Healthy tyres. Current documents. Safer journeys."))}</p><span class="tc-live"><i></i>${e(__("Connected to your fleet records"))}</span></div><div class="tc-hero-label"><span>${e(__("TYRES TRACKED"))}</span><strong>${n(d.total)}</strong><small>${e(__("One view. Every lifecycle."))}</small></div></header>
   <div class="tc-heading"><div><h2>${e(__("Your safety snapshot"))}</h2><p>${e(__("Live overview across records you can access"))}</p></div><span class="tc-pill">${e(__("LIVE DATA"))}</span></div>
   <section class="tc-kpis" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr))">${d.records.map((row,i)=>`<a class="tc-kpi tc-${['green','purple','blue'][i]}" href="${url(row.doctype)}"><div><span>${e(__(row.doctype))}</span><b>↗</b></div><strong>${n(row.count)}</strong><small>${e(__("Open records"))}</small></a>`).join("")}</section>
   <section class="tc-kpis">${[
    ["green", "Mounted tyres", d.statuses.Mounted || 0, "Working on your vehicles", "Tyre Asset", "◉"],
    ["blue", "In stock", d.statuses["In Stock"] || 0, "Ready for the next fitment", "Tyre Asset", "▤"],
    ["purple", "Retreading", d.statuses.Retreading || 0, "A fresh start for every tyre", "Tyre Asset", "↻"],
    ["amber", "Documents due", d.vehicle_access ? d.due + d.expired : null, `Within ${d.window} days, plus expired`, "Fleet Vehicle", "◷"],
   ].map(([color,title,value,hint,dt,icon])=>`<a class="tc-kpi tc-${color}" href="${url(dt)}"><div><span>${e(__(title))}</span><b>${icon}</b></div><strong>${n(value)}</strong><small>${e(__(hint))}</small></a>`).join("")}</section>
   <section class="tc-grid"><article class="tc-panel"><div class="tc-panel-head"><h3>${e(__("Tyre lifecycle"))}</h3><span class="tc-pill">${n(d.total)} ${e(__("TOTAL"))}</span></div><div class="tc-lifecycle"><div class="tc-total"><strong>${n(d.total)}</strong><span>${e(__("tyres tracked"))}</span></div><div class="tc-legend">${["Mounted","In Stock","Retreading","Scrapped"].map(status=>`<div><span><i class="tc-dot tc-${colors[status]}"></i>${e(__(status))}</span><b>${n(d.statuses[status] || 0)}</b></div>`).join("")}</div></div><div class="tc-life-note"><span>${e(__("Expected life reached"))}</span><b>${n(d.life_due)}</b></div></article>
   <article class="tc-panel"><div class="tc-panel-head"><div><h3>${e(__("Document health"))}</h3><p>${e(__("Insurance, PUC, Fitness & Permit"))}</p></div><span class="tc-shield">✓</span></div><div class="tc-health">${[["green","Current",d.valid],["amber","Due soon",d.due],["rose","Expired",d.expired],["blue","Not recorded",d.missing]].map(([color,title,value])=>`<div class="tc-health-tile tc-${color}"><strong>${d.vehicle_access ? n(value) : "—"}</strong><span>${e(__(title))}</span></div>`).join("")}</div><p class="tc-caption">${e(__(d.vehicle_access ? "Active vehicle documents · counts are per document, not per vehicle" : "Vehicle access is required to view compliance health."))}</p></article></section>
   <section class="tc-grid tc-main-grid"><article class="tc-panel"><div class="tc-panel-head"><div><h3>${e(__("Renewal radar"))}</h3><p>${e(__("Prioritise the documents that need you next"))}</p></div><span class="tc-pill tc-amber">${e(__("ATTENTION"))}</span></div>${d.alerts.map(a=>`<a class="tc-alert" href="${url("Fleet Vehicle")}/${encodeURIComponent(a.vehicle)}"><span class="tc-alert-icon">!</span><div><b>${e(a.vehicle)}</b><small>${e(a.document)} · ${e(a.expiry)}</small></div><span class="tc-badge tc-${a.days<0?'rose':'amber'}">${e(a.days<0?__("Expired"):a.days===0?__("Today"):`${a.days} ${__("days")}`)}</span></a>`).join("") || `<div class="tc-empty"><span>✓</span><b>${e(__(d.vehicle_access ? "All clear on the road ahead" : "Compliance visibility restricted"))}</b><p>${e(__(d.vehicle_access ? "No expiry alerts within your configured window." : "Ask your administrator for vehicle access."))}</p></div>`}</article>
   <article class="tc-panel tc-approval"><span class="tc-eyebrow">${e(__("KEEP WORK MOVING"))}</span><h3>${e(__("Approval desk"))}</h3><p>${e(__("Requests waiting for a Fleet Manager's decision"))}</p>${Object.entries(d.pending).map(([dt,value])=>`<a class="tc-approval-row" href="${url(dt)}?workflow_state=Pending%20Approval"><span>${e(__(dt))}</span><strong>${n(value)}</strong><b>→</b></a>`).join("")}<div class="tc-approval-foot">${e(__("Request → Review → Approve"))}</div></article></section>
   <section class="tc-panel"><div class="tc-panel-head"><h3>${e(__("Recent activity"))}</h3><span class="tc-pill">${e(__("LATEST"))}</span></div>${d.activity.map(a=>`<a class="tc-activity" href="${url(a.doctype)}/${encodeURIComponent(a.name)}"><span class="tc-activity-mark tc-blue">↻</span><div><b>${e(a.name)}</b><small>${e(a.vehicle || '')}</small></div><span class="tc-badge tc-${colors[a.workflow_state]||'blue'}">${e(__(a.workflow_state || 'Draft'))}</span></a>`).join("") || `<p class="tc-caption">${e(__("Your movement and renewal logs will appear here."))}</p>`}</section>
   <section class="tc-grid"><article class="tc-panel"><div class="tc-panel-head"><h3>${e(__("Operations"))}</h3></div><div class="tc-actions">${d.links.map((dt,i)=>`<a href="${url(dt)}"><span class="tc-action-icon tc-${['green','purple','blue','amber','rose'][i]}">${['◉','↻','▤','◇','✓'][i]}</span><span>${e(__(dt === 'ToDo' ? 'Compliance Alerts / ToDo' : dt))}</span><b>→</b></a>`).join("")}</div></article><article class="tc-panel"><div class="tc-panel-head"><h3>${e(__("Setup & Approval"))}</h3></div><div class="tc-actions">${d.setup.map((dt,i)=>`<a href="${url(dt)}"><span class="tc-action-icon tc-${i ? 'purple':'blue'}">${i ? '✓':'⚙'}</span><span>${e(__(dt === 'Workflow' ? 'Approval Workflows' : dt))}</span><b>→</b></a>`).join("") || `<p class="tc-caption">${e(__("Setup access is restricted. Contact your administrator."))}</p>`}</div></article></section>
   <footer class="tc-footer"><span>Tyre & Compliance · ${e(__("Safety in every kilometre"))}</span><span>${e(__("Updated"))} ${e(new Date().toLocaleTimeString())}</span></footer>
  `);
 }
 wrapper.tc_refresh = load;
};
frappe.pages["tyre-compliance-dashboard"].on_page_show = wrapper => wrapper.tc_refresh?.();
