/* V10: no fake counts. No external requests in local preview. */
(() => {
  "use strict";
  const repo = "mfdejmon-cmd/dejmon-control-center";
  const publicSite = location.protocol === "https:" &&
      location.hostname === "mfdejmon-cmd.github.io" &&
      /^\/dejmon-control-center(?:\/|$)/.test(location.pathname);
  const goatCode = "dejmon-control-center";
  const states = {visits: null, downloads: null};
  function refreshLabels() {
    const lang = document.documentElement.lang;
    const available = {cs:"Zaznamenáno",en:"Recorded",de:"Erfasst"};
    const unavailable = {cs:"Zatím nedostupné",en:"Not available yet",de:"Noch nicht verfügbar"};
    for (const [k,v] of Object.entries(states)) {
      document.getElementById(k).textContent = v === null ? "—" : (typeof v === "number" ? v.toLocaleString(lang) : v);
      document.getElementById(k+"-status").textContent = (v===null ? unavailable : available)[lang] || unavailable.cs;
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
    return a && typeof a.name==="string" && a.name.endsWith(".deb") && Number.isSafeInteger(a.download_count) && a.download_count>=0;
  }
  async function releases() {
    let count=0;
    for(let page=1; page<=20; page++){
      const rows=await get("https://api.github.com/repos/"+repo+"/releases?per_page=100&page="+page);
      if(!Array.isArray(rows)) throw Error("Unexpected response");
      for(const r of rows){
        if(r.draft || !Array.isArray(r.assets)) continue;
        for(const a of r.assets){
          if(!validAsset(a)) continue;
          count+=a.download_count;
          if(!Number.isSafeInteger(count)) throw Error("Invalid count");

        }
      }
      if(rows.length<100) {
        states.downloads=count;refreshLabels();
        return;
      }
    }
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
