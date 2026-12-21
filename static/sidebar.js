// Sidebar toggles, remembering each choice in this browser:
// - the main button hides or shows the whole sidebar
// - each section with files has an arrow that hides or shows its file list
// - each folder in a section (such as a solver output scenario) hides or shows its files
const root = document.documentElement;
const sidebarToggle = document.getElementById("sidebar-toggle");

function showSidebarState() {
  const collapsed = root.classList.contains("sidebar-collapsed");
  const label = collapsed ? "Show sidebar" : "Hide sidebar";
  sidebarToggle.setAttribute("aria-expanded", String(!collapsed));
  sidebarToggle.setAttribute("aria-label", label);
  sidebarToggle.title = label;
}

sidebarToggle.addEventListener("click", () => {
  const collapsed = root.classList.toggle("sidebar-collapsed");
  localStorage.setItem("sidebarCollapsed", String(collapsed));
  showSidebarState();
});

showSidebarState();

document.querySelectorAll(".section-toggle").forEach((button) => {
  const files = document.getElementById(button.getAttribute("aria-controls"));
  const storageKey = `sectionCollapsed:${button.dataset.section}`;
  const name = button.getAttribute("aria-label").replace(/^Hide /, "");

  function setOpen(open) {
    files.hidden = !open;
    const label = `${open ? "Hide" : "Show"} ${name}`;
    button.setAttribute("aria-expanded", String(open));
    button.setAttribute("aria-label", label);
    button.title = label;
  }

  setOpen(localStorage.getItem(storageKey) !== "true");

  button.addEventListener("click", () => {
    const open = files.hidden;
    localStorage.setItem(storageKey, String(!open));
    setOpen(open);
  });
});

document.querySelectorAll(".group-toggle").forEach((button) => {
  const files = document.getElementById(button.getAttribute("aria-controls"));
  const storageKey = `groupCollapsed:${button.dataset.group}`;
  const name = button.getAttribute("aria-label").replace(/^Hide /, "");

  function setOpen(open) {
    files.hidden = !open;
    const label = `${open ? "Hide" : "Show"} ${name}`;
    button.setAttribute("aria-expanded", String(open));
    button.setAttribute("aria-label", label);
    button.title = label;
  }

  // The group with the open page stays open on load, without changing the saved choice
  setOpen(button.dataset.current === "true" || localStorage.getItem(storageKey) !== "true");

  button.addEventListener("click", () => {
    const open = files.hidden;
    localStorage.setItem(storageKey, String(!open));
    setOpen(open);
  });
});
