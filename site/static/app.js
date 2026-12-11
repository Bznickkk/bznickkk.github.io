/* Libra Média : choix de la ville, sections régionale et locale, recherche.
   Tout est calculé dans le navigateur. La ville choisie est gardée dans le
   stockage local de l'appareil et n'est jamais envoyée. */
(function () {
  "use strict";
  var BASE = window.COCKPIT_BASE || "";
  var CLE = "libra_ville";
  var MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
  var communes = null;

  function norm(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[-'’]/g, " ");
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function dateFr(iso) {
    var d = new Date(iso.length === 16 ? iso + ":00Z" : iso);
    if (isNaN(d)) return "";
    return d.getDate() + " " + MOIS[d.getMonth()] + " à " + String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
  }
  function distance(a, b, c, d) {
    var r = Math.PI / 180, x = (d - b) * r * Math.cos(((a + c) / 2) * r), y = (c - a) * r;
    return Math.sqrt(x * x + y * y) * 6371;
  }
  function lire() { try { return JSON.parse(localStorage.getItem(CLE)); } catch (e) { return null; } }
  function ecrire(v) { try { v ? localStorage.setItem(CLE, JSON.stringify(v)) : localStorage.removeItem(CLE); } catch (e) {} }
  function charger(url) { return fetch(BASE + url).then(function (r) { if (!r.ok) throw r; return r.json(); }); }
  function chargerCommunes() {
    if (communes) return Promise.resolve(communes);
    return charger("donnees/communes.json").then(function (c) { communes = c; return c; });
  }

  function ligneArticle(a) {
    // a = [titre, lien, media, date, commune, departement, lat, lon]
    return '<li><span class="media">' + esc(a[2]) + '</span> <a href="' + esc(a[1]) + '" rel="noopener" target="_blank">' +
      esc(a[0]) + "</a> <time>" + dateFr(a[3]) + "</time>" + (a[4] ? ' <span class="lieu">' + esc(a[4]) + "</span>" : "") + "</li>";
  }

  /* ---------- Accueil : ma ville, ma région, près de chez moi ---------- */
  function initAccueil() {
    var saisie = document.getElementById("saisie-ville");
    if (!saisie) return;
    var liste = document.getElementById("suggestions");
    var regions = window.COCKPIT_REGIONS || {};

    function afficher(ville) {
      document.getElementById("choix-ville").hidden = !!ville;
      document.getElementById("ville-choisie").hidden = !ville;
      if (!ville) return;
      document.getElementById("nom-ville").textContent = ville.nom;
      var reg = regions[ville.region];
      document.getElementById("titre-region").textContent = reg ? "· " + reg[0] : "";
      document.getElementById("titre-local").textContent = "· autour de " + ville.nom;

      var zoneR = document.getElementById("contenu-region");
      charger("donnees/region/" + ville.region + ".json").then(function (sujets) {
        if (!sujets.length) { zoneR.innerHTML = '<p class="vide">Pas de sujet régional repris par plusieurs médias pour le moment.</p>'; return; }
        zoneR.innerHTML = sujets.map(function (s) {
          return '<article class="carte"><h3><a href="' + BASE + "sujet/" + s.id + '.html">' + esc(s.titre) + "</a></h3>" +
            (s.resume ? '<p class="resume">' + esc(s.resume) + "</p>" : "") +
            '<p class="meta">' + s.nb + " média" + (s.nb > 1 ? "s" : "") + " · " + dateFr(s.date) +
            (s.justice ? ' <span class="badge justice">Justice · peines comparées</span>' : "") + "</p></article>";
        }).join("") + (reg ? '<p><a href="' + BASE + "region/" + reg[1] + '.html">Toute l\'actualité ' + esc(reg[0]) + "</a></p>" : "");
      }).catch(function () { zoneR.innerHTML = '<p class="vide">Données régionales indisponibles.</p>'; });

      var zoneL = document.getElementById("contenu-local");
      charger("donnees/dep/" + ville.dep + ".json").then(function (arts) {
        var ici = [], proche = [], dep = [];
        arts.forEach(function (a) {
          if (norm(a[4]) === norm(ville.nom)) ici.push(a);
          else if (a[6] != null && ville.lat != null && distance(ville.lat, ville.lon, a[6], a[7]) <= 25) proche.push(a);
          else dep.push(a);
        });
        function bloc(titre, l, max) {
          return l.length ? "<h3>" + titre + ' <span class="meta">' + l.length + "</span></h3><ul class=\"articles\">" + l.slice(0, max).map(ligneArticle).join("") + "</ul>" : "";
        }
        var html = bloc("À " + esc(ville.nom), ici, 30) + bloc("À moins de 25 km", proche, 30) + bloc("Ailleurs dans le département", dep, 40);
        zoneL.innerHTML = html || '<p class="vide">Pas encore d\'article localisé dans votre département cette semaine.</p>';
      }).catch(function () { zoneL.innerHTML = '<p class="vide">Pas encore d\'article localisé dans votre département cette semaine.</p>'; });
    }

    function choisir(c) {
      var ville = { nom: c[0], dep: c[1], region: c[2], lat: c[3], lon: c[4] };
      ecrire(ville); liste.innerHTML = ""; saisie.value = ""; afficher(ville);
    }

    saisie.addEventListener("input", function () {
      var q = norm(saisie.value.trim());
      if (q.length < 2) { liste.innerHTML = ""; return; }
      chargerCommunes().then(function (cs) {
        var res = cs.filter(function (c) { return norm(c[0]).indexOf(q) === 0; }).slice(0, 8);
        liste.innerHTML = res.map(function (c, i) {
          return '<li><button type="button" data-i="' + cs.indexOf(c) + '">' + esc(c[0]) + " <small>(" + esc(c[1]) + ")</small></button></li>";
        }).join("") || "<li><em>Aucune commune trouvée (seules les communes de plus de 2 000 habitants sont listées, essayez la ville la plus proche).</em></li>";
      });
    });
    liste.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-i]");
      if (b) choisir(communes[+b.dataset.i]);
    });
    document.getElementById("me-localiser").addEventListener("click", function () {
      if (!navigator.geolocation) { alert("La localisation n'est pas disponible sur cet appareil."); return; }
      navigator.geolocation.getCurrentPosition(function (pos) {
        var la = pos.coords.latitude, lo = pos.coords.longitude;
        chargerCommunes().then(function (cs) {
          var best = null, bd = 1e9;
          cs.forEach(function (c) { if (c[3] == null) return; var d = distance(la, lo, c[3], c[4]); if (d < bd) { bd = d; best = c; } });
          if (best) choisir(best);
        });
      }, function () { saisie.focus(); }, { maximumAge: 600000, timeout: 10000 });
    });
    document.getElementById("changer-ville").addEventListener("click", function () {
      document.getElementById("choix-ville").hidden = false; saisie.focus();
    });
    document.getElementById("oublier-ville").addEventListener("click", function () { ecrire(null); location.reload(); });

    afficher(lire());
  }

  /* ---------- Recherche ---------- */
  function initRecherche() {
    var zone = document.getElementById("resultats");
    if (!zone) return;
    var q = new URLSearchParams(location.search).get("q") || "";
    document.getElementById("q").value = q;
    if (!q.trim()) return;
    var etat = document.getElementById("etat-recherche");
    etat.textContent = "Recherche en cours…";
    charger("donnees/recherche.json").then(function (arts) {
      var mots = norm(q).split(/\s+/).filter(Boolean);
      var res = arts.filter(function (a) {
        var t = norm(a[0] + " " + a[2] + " " + a[4]);
        return mots.every(function (m) { return t.indexOf(m) !== -1; });
      });
      etat.textContent = res.length + " article" + (res.length > 1 ? "s" : "") + " pour « " + q + " » sur les 3 derniers jours" + (res.length > 300 ? " (300 plus récents affichés)" : "") + ".";
      zone.innerHTML = res.slice(0, 300).map(ligneArticle).join("");
    }).catch(function () { etat.textContent = "La recherche est momentanément indisponible."; });
  }

  /* ---------- Filtres par rubrique ---------- */
  var filtres = document.getElementById("filtres-rubriques");
  if (filtres) filtres.addEventListener("click", function (e) {
    var b = e.target.closest("button[data-r]");
    if (!b) return;
    filtres.querySelectorAll("button").forEach(function (x) { x.classList.toggle("actif", x === b); });
    document.querySelectorAll("#national .carte").forEach(function (c) {
      c.hidden = b.dataset.r && c.dataset.rubrique !== b.dataset.r;
    });
  });

  initAccueil();
  initRecherche();
})();
