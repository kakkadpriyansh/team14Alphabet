/*
 * ============================================================
 *  WHITE-LABEL SETTINGS  —  the ONLY file you need to edit
 * ============================================================
 *  Change the values below to rebrand the whole console for any
 *  company. No other file needs to change.
 *
 *  - productName   : big name shown in the top bar and browser tab
 *  - tagline       : small line under the name
 *  - logoText      : 1–3 letters shown in the logo square
 *                    (ignored when logoUrl is set)
 *  - logoUrl       : optional image path/URL for your own logo,
 *                    e.g. "logo.png" placed in this folder
 *  - primaryColor  : your brand colour (any CSS colour). All soft
 *                    tints, borders and hovers are worked out from it.
 *  - agentName     : name written into the action log
 *  - companyName   : shown in the footer
 *  - footerNote    : small text in the footer
 *  - showHelpTips  : true = show the "what is this?" help lines
 */
window.BRAND = {
  productName: "Case Precedent Finder",
  tagline: "AI help for support teams: find past fixes, live issues and the right next step",
  logoText: "CP",
  logoUrl: "",
  primaryColor: "#2563eb",
  agentName: "Support Agent",
  companyName: "Your Company",
  footerNote: "Decision-support tool. A person always reviews before anything is sent to a customer.",
  showHelpTips: true,
};

(function applyBrand() {
  const b = window.BRAND;
  const root = document.documentElement;
  root.style.setProperty("--accent", b.primaryColor);

  const setText = (sel, value) => {
    document.querySelectorAll(sel).forEach((el) => {
      el.textContent = value;
    });
  };

  document.addEventListener("DOMContentLoaded", () => {
    document.title = `${b.productName} | Support Console`;
    setText("[data-brand='productName']", b.productName);
    setText("[data-brand='tagline']", b.tagline);
    setText("[data-brand='companyName']", b.companyName);
    setText("[data-brand='footerNote']", b.footerNote);

    const mark = document.querySelector("[data-brand='logo']");
    if (mark) {
      if (b.logoUrl) {
        const img = document.createElement("img");
        img.src = b.logoUrl;
        img.alt = `${b.productName} logo`;
        mark.replaceChildren(img);
        mark.classList.add("has-image");
      } else {
        mark.textContent = b.logoText;
      }
    }

    if (!b.showHelpTips) {
      document.body.classList.add("hide-help");
    }
  });
})();
