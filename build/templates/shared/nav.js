/* shared header navigation: relative links on the site; the public site's links when the page is opened elsewhere (for example as an artifact) */
(function(){const SITE="https://frankiebrig-cis.github.io/federal-identity-security/";
  const nav=document.querySelector(".xnav");if(!nav)return;
  const onSite=/\/(profile|reference|architecture|use-cases)\/?(index\.html)?$/.test(location.pathname);
  if(!onSite)nav.querySelectorAll("a[data-nav]").forEach(a=>{if(a.getAttribute("aria-current")==="page"){a.removeAttribute("href");return}a.href=SITE+a.dataset.nav;a.target="_blank";a.rel="noopener";a.title="Opens the published site"});
})();
