/* Archived DEB counts from the last recorded pre-removal snapshot, 2026-12-21 15:18:34 UTC. */
(() => {
  "use strict";
  const repo = "mfdejmon-cmd/dejmon-control-center";
  const publicSite = location.protocol === "https:" &&
      location.hostname === "mfdejmon-cmd.github.io" &&
      /^\/dejmon-control-center(?:\/|$)/.test(location.pathname);
  const goatCode = "dejmon-control-center";
  const archived = new Map([["v1.0.6",1],["v1.0.5",2],["v1.0.3",3],["v1.0.2",1],["v1.0.1",3],["v1.0.0",2]]);
  const states = {visits: null, downloads: null};
  function refreshLabels() {
    const lang = document.documentElement.lang;
    const available = {cs:"Zaznamenáno",en:"Recorded",de:"Erfasst"};
    const unavailable = {cs:"Zatím nedostupné",en:"Not available yet",de:"Noch nicht verfügbar"};
    const archivedLabel = {cs:"Archiv + aktuální",en:"Archive + current",de:"Archiv + aktuell"};
    const note = {
      cs:"Stažení = aktuální DEB počty a archiv odstraněných balíčků (12 zaznamenaných stažení, bez dvojího započtení). Nejde o počet instalací. Návštěvnost měří GoatCounter; blokování požadavků může skrýt údaj.",
      en:"Downloads = current DEB counts and an archive of removed assets (12 recorded downloads, no double counting). Not installations. GoatCounter measures visits; blocked requests may hide the count.",
      de:"Downloads = aktuelle DEB-Zahlen und Archiv entfernter Dateien (12 erfasste Downloads, ohne Doppelzählung). Keine Installationszahlen. GoatCounter zählt Besuche; blockierte Anfragen können die Anzeige verhindern."
    };
    const noteElement = document.getElementById("counter-note");
    if (noteElement) noteElement.textContent = note[lang] || note.cs;
    for (const [k,v] of Object.entries(states)) {
      document.getElementById(k).textContent = v === null ? "—" : (typeof v === "number" ? v.toLocaleString(lang) : v);
      document.getElementById(k+"-status").textContent = (v===null ? unavailable : k==="downloads" ? archivedLabel : available)[lang] || unavailable.cs;
    }
  }
  window.dccCounters = {refreshLabels};
  async function get(url) {
    const c = new AbortController(), timer = setTimeout(()=>c.abort(),8000);
    try {
      const r=await fetch(url,{signal:c.signal,credentials:"omit",referrerPolicy:"no-referrer"});
      if (!r.ok) {
        if (r.status === 404 && url === "https://"+goatCode+".goatcounter.com/counter/"+encodeURIComponent("/dcc-site")+".json") {
          const data = await r.json();
          if (data.count === "0" && data.count_unique === "0") return data;
        }
        throw Error("HTTP "+r.status);
      }
      return await r.json();
    } finally {clearTimeout(timer);}
  }
  function validAsset(a) {
    return a && typeof a.name==="string" && a.name.toLowerCase().endsWith(".deb") && Number.isSafeInteger(a.download_count) && a.download_count>=0;
  }
  async function visits() {
    if(!/^[a-z0-9-]{2,63}$/.test(goatCode)) return;
    const base="https://"+goatCode+".goatcounter.com";
    if(navigator.doNotTrack!=="1" && navigator.globalPrivacyControl!==true) {
    const script=document.createElement("script");
    script.async=true;
    script.src="https://gc.zgo.at/count.js";
    script.setAttribute("data-goatcounter",base+"/count");
    script.setAttribute("data-goatcounter-settings",JSON.stringify({path:"/dcc-site",title:"Dejmon Control Center",referrer:""}));
    document.head.appendChild(script);
    }
    const data=await get("https://raw.githubusercontent.com/mfdejmon-cmd/dejmon-software-development/statistiky/statistiky.json");
    const p=data.projects?.dcc;
    if(!p)return;
    if(Number.isSafeInteger(p.visits)&&p.visits>=0)states.visits=p.visits;
    if(p.downloads && Number.isSafeInteger(p.archivedDeb)){
      const assets=Object.values(p.downloads.assets||{});
      const deb=assets.filter(a=>a.kind==="deb").reduce((n,a)=>n+a.count,0);
      if(Number.isSafeInteger(deb)&&deb>=0)states.downloads=deb+p.archivedDeb;
    }
    refreshLabels();
  }
  refreshLabels();
  if(publicSite){visits().catch(()=>{});}
})();
