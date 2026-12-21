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
  async function releases() {
    const totals = new Map();
    for(let page=1; page<=20; page++){
      const rows=await get("https://api.github.com/repos/"+repo+"/releases?per_page=100&page="+page);
      if(!Array.isArray(rows)) throw Error("Unexpected response");
      for(const r of rows){
        if(!r || r.draft) continue;
        if(typeof r.tag_name!=="string" || totals.has(r.tag_name) || !Array.isArray(r.assets)) throw Error("Invalid release");
        let assets=r.assets;
        if(assets.length>=100){
          if(!Number.isSafeInteger(r.id)) throw Error("Invalid release ID");
          assets=[];
          for(let ap=1;ap<=20;ap++){
            const part=await get("https://api.github.com/repos/"+repo+"/releases/"+r.id+"/assets?per_page=100&page="+ap);
            if(!Array.isArray(part)) throw Error("Invalid assets");
            assets.push(...part);
            if(part.length<100) break;
            if(ap===20) throw Error("Asset pagination");
          }
        }
        let count=0;
        for(const a of assets){
          if(!a || typeof a.name!=="string") throw Error("Invalid asset");
          if(!a.name.toLowerCase().endsWith(".deb")) continue;
          if(!validAsset(a)) throw Error("Invalid count");
          count+=a.download_count;
          if(!Number.isSafeInteger(count)) throw Error("Invalid count");
        }
        totals.set(r.tag_name,count);
      }
      if(rows.length<100) {
        for(const [tag,n] of archived) totals.set(tag,(totals.get(tag)??0)+n);
        const count=[...totals.values()].reduce((a,b)=>a+b,0);
        if(!Number.isSafeInteger(count)) throw Error("Invalid total");
        states.downloads=count;refreshLabels();
        return;
      }
    }
    throw Error("Release pagination");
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
    const data=await get(base+"/counter/"+encodeURIComponent("/dcc-site")+".json");
    if(typeof data.count==="string" && /^[\d\s,.]+$/.test(data.count)) {
      states.visits=data.count;refreshLabels();
    }
  }
  refreshLabels();
  if(publicSite){releases().catch(()=>{});visits().catch(()=>{});}
})();
