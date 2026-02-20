function initSidebarMenu() {
  const triggers = document.querySelectorAll("[data-menu-trigger]");
  triggers.forEach((trigger) => {
    trigger.addEventListener("click", () => {
      const group = trigger.closest("[data-menu-group]");
      const submenu = group ? group.querySelector(":scope > [data-submenu]") : null;
      if (!group || !submenu) return;

      const isOpen = group.classList.contains("open");
      group.classList.toggle("open", !isOpen);
      submenu.classList.toggle("open", !isOpen);
    });
  });
}

function initTopbarPopups() {
  const quickLinksBtn = document.getElementById("quickLinksBtn");
  const quickLinksPopup = document.getElementById("quickLinksPopup");
  const profileMenuBtn = document.getElementById("profileMenuBtn");
  const profilePopup = document.getElementById("profilePopup");

  const closeAll = () => {
    if (quickLinksPopup) quickLinksPopup.classList.remove("open");
    if (profilePopup) profilePopup.classList.remove("open");
  };

  if (quickLinksBtn && quickLinksPopup) {
    quickLinksBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      const isOpen = quickLinksPopup.classList.contains("open");
      closeAll();
      quickLinksPopup.classList.toggle("open", !isOpen);
    });
  }

  if (profileMenuBtn && profilePopup) {
    profileMenuBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      const isOpen = profilePopup.classList.contains("open");
      closeAll();
      profilePopup.classList.toggle("open", !isOpen);
    });
  }

  document.addEventListener("click", closeAll);
}

function initDashboardFilters() {
  const tabWrap = document.getElementById("dashboardTabs");
  if (!tabWrap) return;

  const tabs = tabWrap.querySelectorAll("[data-dash-tab]");
  const cards = document.querySelectorAll("[data-dash-card]");
  const sections = document.querySelectorAll("[data-dash-section]");

  const applyFilter = (key) => {
    cards.forEach((card) => {
      const cardType = card.getAttribute("data-dash-card");
      card.classList.toggle("dash-hidden", key !== "all" && cardType !== key);
    });

    sections.forEach((section) => {
      const sectionType = section.getAttribute("data-dash-section");
      section.classList.toggle("dash-hidden", key !== "all" && sectionType !== key);
    });
  };

  tabs.forEach((tab) => {
    tab.addEventListener("click", (event) => {
      event.preventDefault();
      const key = tab.getAttribute("data-dash-tab") || "all";
      tabs.forEach((item) => item.classList.remove("active"));
      tab.classList.add("active");
      applyFilter(key);
    });
  });
}

window.addEventListener("DOMContentLoaded", () => {
  initSidebarMenu();
  initTopbarPopups();
  initDashboardFilters();
});
