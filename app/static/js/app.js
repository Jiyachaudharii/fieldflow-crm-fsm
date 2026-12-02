/* FieldFlow front-end behaviour (no inline scripts - CSP: script-src 'self') */
(function () {
  "use strict";

  // Mobile sidebar
  const sidebar = document.getElementById("ffSidebar");
  const backdrop = document.getElementById("ffBackdrop");
  document.querySelectorAll("[data-ff-toggle='sidebar']").forEach((btn) =>
    btn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      backdrop.classList.toggle("show");
    })
  );
  if (backdrop) backdrop.addEventListener("click", () => {
    sidebar.classList.remove("open");
    backdrop.classList.remove("show");
  });

  // Topbar border on scroll
  const topbar = document.querySelector(".ff-topbar");
  if (topbar) window.addEventListener("scroll", () => topbar.classList.toggle("scrolled", window.scrollY > 4));

  // Confirmation for destructive actions: <form data-confirm="...">
  document.querySelectorAll("form[data-confirm]").forEach((form) =>
    form.addEventListener("submit", (e) => {
      if (!window.confirm(form.dataset.confirm)) e.preventDefault();
    })
  );

  // Loading state on submit (prevents double submission)
  document.querySelectorAll("form").forEach((form) =>
    form.addEventListener("submit", (e) => {
      if (e.defaultPrevented || form.method.toLowerCase() !== "post") return;
      const btn = e.submitter || form.querySelector("button[type=submit]");
      if (btn) setTimeout(() => { btn.classList.add("btn-loading"); btn.disabled = true; }, 0);
    })
  );

  // Clickable table rows: <tr data-href="...">
  document.querySelectorAll("tr[data-href]").forEach((row) => {
    row.classList.add("row-link");
    row.addEventListener("click", (e) => {
      if (e.target.closest("a, button, form, input, select")) return;
      window.location = row.dataset.href;
    });
  });

  // Auto-submit filters: <select data-autosubmit>
  document.querySelectorAll("[data-autosubmit]").forEach((el) =>
    el.addEventListener("change", () => el.form.submit())
  );

  // Demo login buttons on the sign-in page
  document.querySelectorAll("[data-demo-email]").forEach((btn) =>
    btn.addEventListener("click", () => {
      document.getElementById("email").value = btn.dataset.demoEmail;
      document.getElementById("password").value = btn.dataset.demoPassword;
      document.getElementById("password").focus();
    })
  );

  // Keep appointment end after start when start changes
  const start = document.getElementById("scheduled_start");
  const end = document.getElementById("scheduled_end");
  if (start && end) start.addEventListener("change", () => {
    if (!start.value) return;
    const s = new Date(start.value);
    if (!end.value || new Date(end.value) <= s) {
      const e = new Date(s.getTime() + 2 * 3600 * 1000);
      const pad = (n) => String(n).padStart(2, "0");
      end.value = `${e.getFullYear()}-${pad(e.getMonth() + 1)}-${pad(e.getDate())}T${pad(e.getHours())}:${pad(e.getMinutes())}`;
    }
  });

  // Auto-dismiss success flashes
  document.querySelectorAll(".ff-flash.alert-success").forEach((el) =>
    setTimeout(() => { el.style.transition = "opacity .4s"; el.style.opacity = "0"; setTimeout(() => el.remove(), 400); }, 4500)
  );
})();
