/* Cartographer public site.
   Progressive enhancement only: the submit button is disabled until this
   script runs, so a JS-less browser can never fire a bare GET with form
   fields in the URL. Three modes, decided by config (stamped at build and
   mirrored in config.js): Supabase POST, mailto compose, or — with nothing
   configured — an honest "not taking entries yet" notice. No tracking, no
   storage, no third-party calls beyond the configured waitlist endpoint,
   and that only on an explicit submit. */
(function () {
  "use strict";

  var cfg = window.SITE_CONFIG || {};
  var hasSupabase = Boolean(cfg.supabaseUrl && cfg.supabaseAnonKey);
  var hasMailto = Boolean(cfg.waitlistEmail);

  /* ----- open-source page: repository slot ----- */
  var repoSlot = document.getElementById("repo-slot");
  if (repoSlot && cfg.repoUrl) {
    repoSlot.textContent = "The code lives at ";
    var repoLink = document.createElement("a");
    repoLink.href = cfg.repoUrl;
    repoLink.textContent = cfg.repoUrl.replace(/^https?:\/\//, "");
    repoSlot.appendChild(repoLink);
    repoSlot.appendChild(document.createTextNode("."));
  }

  /* ----- copy buttons (integrations matrix) -----
     Buttons ship hidden and are revealed here, so a JS-less page never
     shows a control that cannot work. Clipboard access only ever touches
     the adjacent snippet text, only on click. Feedback goes three ways:
     the visible label, the accessible name (kept in sync so the announced
     name matches what sighted users see), and a shared role=status live
     region. The button is never disabled — that would drop keyboard focus
     mid-page — a re-entry flag absorbs double-clicks instead. */
  var copyButtons = document.querySelectorAll("[data-copy]");
  var copyStatus = null;
  if (copyButtons.length) {
    copyStatus = document.createElement("p");
    copyStatus.className = "sr-only";
    copyStatus.setAttribute("role", "status");
    document.body.appendChild(copyStatus);
  }
  Array.prototype.forEach.call(copyButtons, function (button) {
    button.hidden = false;
    var busy = false;
    button.addEventListener("click", function () {
      if (busy) return;
      var pre = button.parentElement.querySelector("pre");
      var text = pre ? pre.textContent : "";
      function flash(label, announcement) {
        busy = true;
        var originalText = button.textContent;
        var originalLabel = button.getAttribute("aria-label");
        button.textContent = label;
        button.setAttribute("aria-label", label + " — " + originalLabel);
        button.classList.add("is-flashing");
        copyStatus.textContent = announcement;
        window.setTimeout(function () {
          button.textContent = originalText;
          button.setAttribute("aria-label", originalLabel);
          button.classList.remove("is-flashing");
          busy = false;
        }, 1600);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(
          function () { flash("Copied", "Copied to clipboard."); },
          function () { flash("Select + copy", "Copy failed — select the snippet text and copy it manually."); }
        );
      } else {
        flash("Select + copy", "Automatic copy isn't available here — select the snippet text and copy it manually.");
      }
    });
  });

  /* ----- waitlist form ----- */
  var form = document.getElementById("waitlist-form");
  if (!form) return;

  var submitButton = form.querySelector("[data-enable-on-js]");
  if (submitButton) submitButton.removeAttribute("disabled");

  var emailInput = document.getElementById("wl-email");
  var emailError = document.getElementById("wl-email-error");
  var done = document.getElementById("waitlist-done");
  var doneTitle = document.getElementById("waitlist-done-title");
  var doneText = document.getElementById("waitlist-done-text");
  var submitting = false;

  function showDone(title, message) {
    if (title && doneTitle) doneTitle.textContent = title;
    if (message && doneText) doneText.textContent = message;
    form.hidden = true;
    done.hidden = false;
    done.setAttribute("tabindex", "-1");
    done.focus();
  }

  function showNotice(message) {
    var existing = form.querySelector(".form-submit-error");
    if (existing) existing.remove();
    var p = document.createElement("p");
    p.className = "form-submit-error";
    p.setAttribute("role", "alert");
    p.textContent = message;
    form.appendChild(p);
  }

  function mailtoCompose(name, email, useCase) {
    var subject = "Waitlist: " + (cfg.productName || "the product");
    var body =
      "Please add me to the waitlist.\n\n" +
      "Email: " + email + "\n" +
      (name ? "Name: " + name + "\n" : "") +
      (useCase ? "I'd use it for: " + useCase + "\n" : "");
    window.location.href =
      "mailto:" + encodeURIComponent(cfg.waitlistEmail) +
      "?subject=" + encodeURIComponent(subject) +
      "&body=" + encodeURIComponent(body);
    showDone(
      "One send left.",
      "Your mail app should have opened with the note ready — press send there and you're on the list."
    );
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (submitting) return;

    var honeypot = document.getElementById("wl-website");
    var name = (document.getElementById("wl-name").value || "").trim();
    var email = (emailInput.value || "").trim();
    var useCase = (document.getElementById("wl-use").value || "").trim();

    /* Bots that fill every field get a quiet success and no request. */
    if (honeypot && honeypot.value) {
      showDone();
      return;
    }

    var emailOk = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
    emailError.hidden = emailOk;
    emailInput.setAttribute("aria-invalid", emailOk ? "false" : "true");
    if (!emailOk) {
      emailInput.focus();
      return;
    }

    if (hasSupabase) {
      submitting = true;
      fetch(cfg.supabaseUrl.replace(/\/+$/, "") + "/rest/v1/waitlist", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          apikey: cfg.supabaseAnonKey,
          Authorization: "Bearer " + cfg.supabaseAnonKey,
          Prefer: "return=minimal"
        },
        body: JSON.stringify({
          name: name || null,
          email: email,
          use_case: useCase || null
        })
      })
        .then(function (response) {
          if (!response.ok) throw new Error("waitlist insert failed: " + response.status);
          showDone();
        })
        .catch(function () {
          submitting = false;
          showNotice(
            "That didn't go through — the waitlist service may be unreachable. Nothing was stored; please try again in a moment."
          );
        });
      return;
    }

    if (hasMailto) {
      mailtoCompose(name, email, useCase);
      return;
    }

    /* Nothing configured: say so instead of faking a signup. */
    showNotice(
      "This copy of the site isn't taking waitlist entries yet — no address has been published. Nothing was stored; please check back soon."
    );
  });
})();
