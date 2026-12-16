(() => {
  // ../fleet_pulse/fleet_pulse/public/js/fleet_navigation.bundle.js
  (() => {
    const dashboardFor = (pathname) => {
      const route = decodeURIComponent(pathname).replace(/^\/app\//, "").replace(/\/$/, "");
      if (route === "tyre-&-compliance" || route === "workspace/Tyre & Compliance")
        return "tyre-compliance-dashboard";
      if (route === "fleet-pluse" || route === "workspace/Fleet Pluse")
        return "fleet-dashboard";
      if (route === "driver-settlement-hub" || route === "workspace/Driver Settlement Hub")
        return "driver-settlement-dashboard";
      if (route === "freight-billing" || route === "workspace/Freight Billing")
        return "freight-billing-dashboard";
    };
    document.addEventListener("click", (event) => {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)
        return;
      const anchor = event.target.closest("a[href]");
      if (!anchor || anchor.target === "_blank")
        return;
      const url = new URL(anchor.href, window.location.href);
      const target = dashboardFor(url.pathname);
      if (url.origin !== window.location.origin || !target)
        return;
      event.preventDefault();
      event.stopImmediatePropagation();
      frappe.set_route(target);
    }, true);
    const redirect = () => {
      const target = dashboardFor(window.location.pathname);
      if (target)
        frappe.set_route(target);
    };
    $(document).ready(() => {
      const labelSettlementWorkspace = () => {
        document.querySelectorAll('.desk-sidebar-item a[href="/app/driver-settlement-hub"] .sidebar-item-label').forEach((label) => {
          const text = __("Driver Settlement");
          if (label.textContent !== text)
            label.textContent = text;
        });
      };
      labelSettlementWorkspace();
      new MutationObserver(labelSettlementWorkspace).observe(document.body, { childList: true, subtree: true });
      frappe.router.on("change", redirect);
      redirect();
    });
  })();
})();
//# sourceMappingURL=fleet_navigation.bundle.SA4GPSLG.js.map
