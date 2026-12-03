"use strict";
function highlightNavigation() {
  const submenu=document.querySelector(".site-subnav");
  if(submenu) submenu.hidden=!location.pathname.endsWith("research.html");
  const section=location.pathname.endsWith("research.html") ? (location.hash.slice(1)||"overview") : "employees";
  document.querySelectorAll(".site-nav a").forEach(link=>{
    const active=link.dataset.section===section;
    link.classList.toggle("active",active);
    link.classList.toggle("parent-active",link.dataset.section==="overview" && ["research","models","calculator"].includes(section));
    if(active) link.setAttribute("aria-current","page");
    else link.removeAttribute("aria-current");
  });
}
window.addEventListener("hashchange",highlightNavigation);
highlightNavigation();
