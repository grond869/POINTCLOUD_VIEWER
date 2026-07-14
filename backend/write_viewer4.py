import sys
tsx = r"""
import { useEffect, useRef, useState } from "react";
import maplibregl, { Map, type MapMouseEvent } from "maplibre-gl";
import { LidarControl } from "maplibre-gl-lidar";
import { MapboxOverlay } from "@deck.gl/mapbox";
import { ScatterplotLayer, PathLayer } from "@deck.gl/layers";
import * as turf from "@turf/turf";
import "maplibre-gl/dist/maplibre-gl.css";
import "maplibre-gl-lidar/style.css";

const BACKEND = "http://127.0.0.1:8765";
const DEFAULT_COPC = `${BACKEND}/files/catalog/pointclouds/display/corr_Job_20260303_0808_Track11_Scanner2_27_DISPLAY_EPSG4326.copc.laz`;
const DEFAULT_BBOX = `${BACKEND}/files/catalog/pointclouds/qa/corr_Job_20260303_0808_Track11_Scanner2_27_DISPLAY_EPSG4326.copc_bbox_wgs84.geojson`;
const MANIFEST    = `${BACKEND}/files/catalog/manifest.json`;

type ViewerStatus = "idle"|"map-ready"|"loading"|"loaded"|"error";
type BasemapMode  = "dark"|"osm"|"none";
type MeasureType  = "length"|"area"|"volume";
type ActiveMode   = "none"|"measure"|"xsection";
interface MP { lon:number; lat:number; z:number|null; }

function calcResult(pts:MP[], type:MeasureType):string {
  if (pts.length<2) return `${pts.length} pt — click on point cloud`;
  if (type==="length") {
    let d2=0,d3=0;
    for (let i=1;i<pts.length;i++){
      const dH=new maplibregl.LngLat(pts[i-1].lon,pts[i-1].lat).distanceTo(new maplibregl.LngLat(pts[i].lon,pts[i].lat));
      d2+=dH; const dZ=(pts[i].z??0)-(pts[i-1].z??0); d3+=Math.sqrt(dH*dH+dZ*dZ);
    }
    return pts.every(p=>p.z!=null)
      ? `3D: ${d3.toFixed(3)} m  |  2D: ${d2.toFixed(3)} m  |  ${pts.length} pts`
      : `2D: ${d2.toFixed(3)} m  |  ${pts.length} pts  (no Z)`;
  }
  if (pts.length<3) return `${pts.length} pts — need 3+ for ${type}`;
  const ring=[...pts.map(p=>[p.lon,p.lat]),[pts[0].lon,pts[0].lat]];
  const area=turf.area(turf.polygon([ring]));
  if (type==="area") return `Area: ${area.toFixed(2)} m²`;
  const zv=pts.filter(p=>p.z!=null).map(p=>p.z!);
  if (zv.length<2) return `Area: ${area.toFixed(2)} m²  (no Z)`;
  const minZ=Math.min(...zv),maxZ=Math.max(...zv),avgZ=zv.reduce((a,b)=>a+b,0)/zv.length;
  return `Area: ${area.toFixed(2)} m²  |  dZ: ${(maxZ-minZ).toFixed(3)} m  |  Est.Vol: ${(area*(avgZ-minZ)).toFixed(2)} m³`;
}

function ElevChart({data}:{data:{d:number;z:number}[]}) {
  if (!data.length) return null;
  const W=216,H=72,pX=24,pY=8;
  const maxD=Math.max(...data.map(p=>p.d));
  const minZ=Math.min(...data.map(p=>p.z)),maxZ=Math.max(...data.map(p=>p.z)),dZ=maxZ-minZ||1;
  const sx=(d:number)=>pX+(d/maxD)*(W-pX-4);
  const sy=(z:number)=>H-pY-((z-minZ)/dZ)*(H-2*pY);
  const pts=data.map(p=>`${sx(p.d).toFixed(1)},${sy(p.z).toFixed(1)}`).join(" ");
  const area=`${pX},${(H-pY).toFixed(1)} `+pts+` ${sx(maxD).toFixed(1)},${(H-pY).toFixed(1)}`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{width:"100%",background:"var(--surface-2)",borderRadius:"var(--radius-sm)",display:"block"}}>
      <polygon points={area} fill="rgba(56,189,248,0.12)"/>
      <polyline points={pts} fill="none" stroke="#38bdf8" strokeWidth="1.5"/>
      <text x="2" y={pY+4} fontSize="7.5" fill="var(--text-faint)">{maxZ.toFixed(1)}m</text>
      <text x="2" y={H-pY+1} fontSize="7.5" fill="var(--text-faint)">{minZ.toFixed(1)}m</text>
      <text x={W/2} y={H-1} fontSize="7.5" fill="var(--text-faint)" textAnchor="middle">{maxD.toFixed(0)}m</text>
    </svg>
  );
}

export default function RailwayLidarViewer() {
  const mapContainerRef=useRef<HTMLDivElement|null>(null);
  const mapRef=useRef<Map|null>(null);
  const lidarRef=useRef<LidarControl|null>(null);
  const deckRef=useRef<any>(null);
  const basemapIdsRef=useRef<string[]>([]);
  const xsMarkersRef=useRef<maplibregl.Marker[]>([]);

  const [panelOpen,setPanelOpen]=useState(true);
  const [bboxUrl,setBboxUrl]=useState(DEFAULT_BBOX);
  const [catalog,setCatalog]=useState<any[]>([]);
  const [selDs,setSelDs]=useState("");
  const [checked,setChecked]=useState<string[]>([]);
  const [status,setStatus]=useState<ViewerStatus>("idle");
  const [msg,setMsg]=useState("Initializing...");
  const [basemap,setBasemap]=useState<BasemapMode>("dark");
  const [colorScheme,setColorScheme]=useState("rgb");
  const [activeMode,setActiveMode]=useState<ActiveMode>("none");
  const [msrType,setMsrType]=useState<MeasureType>("length");
  const [msrPts,setMsrPts]=useState<MP[]>([]);
  const [msrResult,setMsrResult]=useState("");
  const [xsPts,setXsPts]=useState<{lon:number,lat:number}[]>([]);
  const [xsProfile,setXsProfile]=useState<{d:number,z:number}[]>([]);
  const [xsLoading,setXsLoading]=useState(false);

  const activeModeRef=useRef<ActiveMode>("none");
  const msrTypeRef=useRef<MeasureType>("length");
  const selDsRef=useRef("");
  const xsPtsRef=useRef<{lon:number,lat:number}[]>([]);
  useEffect(()=>{activeModeRef.current=activeMode;},[activeMode]);
  useEffect(()=>{msrTypeRef.current=msrType;},[msrType]);
  useEffect(()=>{selDsRef.current=selDs;},[selDs]);
  useEffect(()=>{xsPtsRef.current=xsPts;},[xsPts]);

  // Map init
  useEffect(()=>{
    if (!mapContainerRef.current||mapRef.current) return;
    const map=new maplibregl.Map({
      container:mapContainerRef.current,
      style:"https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
      center:[5.35180057,52.15862028],zoom:17,pitch:60,bearing:0,maxPitch:85,attributionControl:false
    });
    map.addControl(new maplibregl.NavigationControl({visualizePitch:true}),"top-left");
    map.addControl(new maplibregl.AttributionControl({compact:true}),"bottom-right");
    const deck=new MapboxOverlay({interleaved:false,layers:[]});
    map.addControl(deck as unknown as maplibregl.IControl);
    deckRef.current=deck;

    map.on("load",async()=>{
      basemapIdsRef.current=map.getStyle().layers.map(l=>l.id);
      map.addSource("osm-src",{type:"raster",tiles:["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],tileSize:256});
      map.addLayer({id:"osm-layer",type:"raster",source:"osm-src",layout:{visibility:"none"},paint:{"raster-opacity":1}});
      const lidar=new LidarControl({title:"LiDAR",collapsed:true,pointSize:1,colorScheme:"rgb",
        pickable:true,autoZoom:true,pointBudget:1_000_000,streamingPointBudget:5_000_000,copcLoadingMode:"dynamic"});
      lidar.on("loadstart",()=>{setStatus("loading");setMsg("Loading...");});
      lidar.on("load",()=>{setStatus("loaded");setMsg("Loaded");lidar.flyToPointCloud();});
      lidar.on("loaderror",()=>{setStatus("error");setMsg("Load failed.");});
      map.addControl(lidar,"top-right");
      mapRef.current=map; lidarRef.current=lidar;
      const dynSize=()=>{
        const z=map.getZoom();let s=0.04;
        if(z<8)s=0.02;else if(z<10)s=0.04;else if(z<12)s=0.07;
        else if(z<14)s=0.12;else if(z<16)s=0.35;else if(z<18)s=0.8;else s=1.3;
        lidar.setPointSize(s);
      };
      dynSize();map.on("zoom",dynSize);map.on("zoomend",dynSize);
      setStatus("map-ready");setMsg("Map ready.");
      try{lidar.unloadPointCloud();await lidar.loadPointCloud(DEFAULT_COPC,{loadingMode:"full"});lidar.flyToPointCloud();}
      catch{setStatus("error");setMsg("Auto-load failed.");}
    });
    return()=>{deckRef.current=null;mapRef.current?.remove();mapRef.current=null;};
  },[]);

  // deck.gl measurement layers
  useEffect(()=>{
    const deck=deckRef.current; if(!deck) return;
    const valid=msrPts.filter(p=>p.z!=null);
    const layers:any[]=[];
    if(valid.length>0){
      layers.push(new ScatterplotLayer({
        id:"msr-pts",data:valid,
        getPosition:(p:any)=>[p.lon,p.lat,p.z],
        getRadius:0.5,getFillColor:[249,115,22,255],
        getLineColor:[255,255,255,200],stroked:true,
        lineWidthMinPixels:1.5,radiusMinPixels:7,
      }));
    }
    if(valid.length>=2&&msrType==="length"){
      layers.push(new PathLayer({
        id:"msr-line",data:[{path:valid.map((p:any)=>[p.lon,p.lat,p.z])}],
        getPath:(d:any)=>d.path,getColor:[249,115,22,200],getWidth:3,widthMinPixels:2,
      }));
    }
    if(valid.length>=3&&msrType!=="length"){
      const ring=[...valid.map((p:any)=>[p.lon,p.lat,p.z]),[valid[0].lon,valid[0].lat,valid[0].z]];
      layers.push(new PathLayer({
        id:"msr-poly",data:[{path:ring}],
        getPath:(d:any)=>d.path,getColor:[249,115,22,200],getWidth:3,widthMinPixels:2,
      }));
    }
    deck.setProps({layers});
  },[msrPts,msrType]);

  // Click handler
  useEffect(()=>{
    const map=mapRef.current; if(!map) return;
    const onClick=async(e:MapMouseEvent)=>{
      const mode=activeModeRef.current;
      const lon=e.lngLat.lng,lat=e.lngLat.lat;
      if(mode==="measure"){
        let z:number|null=null;
        const dsId=selDsRef.current;
        if(dsId){try{const r=await fetch(`${BACKEND}/nearest?dataset_id=${dsId}&lon=${lon}&lat=${lat}`);if(r.ok){const d=await r.json();z=Number(d.nearest.z);}}catch{}}
        setMsrPts(prev=>{const next=[...prev,{lon,lat,z}];setMsrResult(calcResult(next,msrTypeRef.current));return next;});
      }
      if(mode==="xsection"){
        const cur=xsPtsRef.current;
        const mk=new maplibregl.Marker({color:"#38bdf8"}).setLngLat([lon,lat]).addTo(map);
        xsMarkersRef.current.push(mk);
        const next=[...cur,{lon,lat}];
        xsPtsRef.current=next;
        setXsPts(next);
        if(next.length===2){
          xsMarkersRef.current.forEach(m=>m.remove());xsMarkersRef.current=[];
          setActiveMode("none");xsPtsRef.current=[];setXsPts([]);
          doFetchXS(next[0],next[1]);
        }
      }
    };
    map.on("click",onClick);
    return()=>{map.off("click",onClick);};
  },[activeMode]);

  const doFetchXS=async(p1:{lon:number,lat:number},p2:{lon:number,lat:number})=>{
    const dsId=selDsRef.current;
    if(!dsId){setMsg("Select and load a dataset first (for Z data)");return;}
    setXsLoading(true);
    try{
      const url=`${BACKEND}/cross_section?dataset_id=${dsId}&lon1=${p1.lon}&lat1=${p1.lat}&lon2=${p2.lon}&lat2=${p2.lat}`;
      const r=await fetch(url);if(!r.ok) throw new Error();
      const data=await r.json();
      setXsProfile(data.profile);
      setMsg(`XSection: ${data.line_length_m.toFixed(0)}m | ${data.points_used} pts`);
    }catch{setMsg("Cross section failed. Load a dataset first.");}
    setXsLoading(false);
  };

  const setBasemapMode=(mode:BasemapMode)=>{
    const map=mapRef.current;if(!map) return;
    const show=mode!=="none";
    basemapIdsRef.current.forEach(id=>{try{map.setLayoutProperty(id,"visibility",show?"visible":"none");}catch{}});
    if(map.getLayer("osm-layer")) map.setLayoutProperty("osm-layer","visibility",mode==="osm"?"visible":"none");
    setBasemap(mode);
  };

  const setLidarCS=(scheme:string)=>{
    const lidar=lidarRef.current as any;
    try{if(typeof lidar?.setColorScheme==="function"){lidar.setColorScheme(scheme);setColorScheme(scheme);}}catch{}
  };

  const loadCatalog=async()=>{
    try{
      const r=await fetch(MANIFEST);if(!r.ok) throw new Error();
      const m=await r.json();const datasets=m.datasets??[];
      setCatalog(datasets);
      if(datasets.length>0&&!selDs){
        setSelDs(datasets[0].id);setChecked([datasets[0].id]);
        if(datasets[0]?.qa?.bbox_geojson_url) setBboxUrl(datasets[0].qa.bbox_geojson_url);
      }
      setStatus("loaded");setMsg(`Catalog: ${datasets.length} datasets`);
    }catch{setStatus("error");setMsg("Catalog load failed.");}
  };

  const loadChecked=async()=>{
    const lidar=lidarRef.current;if(!lidar) return;
    const datasets=catalog.filter(d=>checked.includes(d.id));
    if(!datasets.length){setMsg("No datasets checked.");return;}
    setSelDs(datasets[0].id);
    if(datasets[0]?.qa?.bbox_geojson_url) setBboxUrl(datasets[0].qa.bbox_geojson_url);
    setStatus("loading");setMsg(`Loading ${datasets.length}...`);
    lidar.unloadPointCloud();
    const ok:string[]=[],fail:string[]=[];
    for(const ds of datasets){
      try{await lidar.loadPointCloud(ds.display.url,{loadingMode:datasets.length<=3?"full":"dynamic"});ok.push(ds.id);}
      catch{fail.push(ds.id);}
    }
    lidar.flyToPointCloud();
    setStatus(fail.length?"error":"loaded");
    setMsg(fail.length?`Loaded:${ok.length} Failed:${fail.length}`:`${ok.length} loaded`);
  };

  const toggleChecked=(id:string)=>{
    const ds=catalog.find(d=>d.id===id);
    setSelDs(id);if(ds?.qa?.bbox_geojson_url) setBboxUrl(ds.qa.bbox_geojson_url);
    setChecked(prev=>prev.includes(id)?prev.filter(x=>x!==id):[...prev,id]);
  };

  const clearMsr=()=>{setMsrPts([]);setMsrResult("");};
  const undoMsr=()=>{setMsrPts(prev=>{const next=prev.slice(0,-1);setMsrResult(next.length>0?calcResult(next,msrType):"");return next;});};

  const exportMsrGeoJSON=()=>{
    if(!msrPts.length) return;
    const feats:any[]=msrPts.map((p,i)=>({type:"Feature",geometry:{type:"Point",coordinates:p.z!=null?[p.lon,p.lat,p.z]:[p.lon,p.lat]},properties:{idx:i+1,z:p.z,type:msrType}}));
    if(msrType==="length"&&msrPts.length>=2) feats.push({type:"Feature",geometry:{type:"LineString",coordinates:msrPts.map(p=>p.z!=null?[p.lon,p.lat,p.z]:[p.lon,p.lat])},properties:{type:"line",result:msrResult}});
    if(msrType!=="length"&&msrPts.length>=3){
      const ring=[...msrPts.map(p=>p.z!=null?[p.lon,p.lat,p.z]:[p.lon,p.lat]),msrPts[0].z!=null?[msrPts[0].lon,msrPts[0].lat,msrPts[0].z]:[msrPts[0].lon,msrPts[0].lat]];
      feats.push({type:"Feature",geometry:{type:"Polygon",coordinates:[ring]},properties:{type:msrType,result:msrResult}});
    }
    const blob=new Blob([JSON.stringify({type:"FeatureCollection",features:feats},null,2)],{type:"application/json"});
    const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=`msr_${msrType}_${Date.now()}.geojson`;a.click();
  };

  const exportXSCSV=()=>{
    if(!xsProfile.length) return;
    const csv="distance_m,z_m\n"+xsProfile.map(p=>`${p.d},${p.z}`).join("\n");
    const blob=new Blob([csv],{type:"text/csv"});
    const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=`xs_${Date.now()}.csv`;a.click();
  };

  const setView=(mode:"top"|"oblique"|"north")=>{
    const map=mapRef.current;if(!map) return;
    if(mode==="top") map.easeTo({pitch:0,bearing:0,duration:500});
    if(mode==="oblique") map.easeTo({pitch:65,duration:500});
    if(mode==="north") map.easeTo({bearing:0,duration:500});
  };

  return (
    <div className={`viewer-shell ${panelOpen?"":"panel-closed"}`}>
      <main className="map-wrap"><div ref={mapContainerRef} className="map-container"/></main>
      <aside className="sidebar">
        <button className="drawer-toggle" onClick={()=>setPanelOpen(!panelOpen)}>{panelOpen?">":"<"}</button>
        {panelOpen&&(
          <div className="sidebar-content">
            <div className="sidebar-header">
              <span className="sidebar-eyebrow">Railway Tools</span>
              <h1 className="sidebar-title">LiDAR Viewer</h1>
            </div>

            <section className="tool-section">
              <div className="section-label">Display</div>
              <div className="btn-group">
                {(["dark","osm","none"] as BasemapMode[]).map(m=>(
                  <button key={m} className={basemap===m?"btn btn-active btn-sm":"btn btn-sm"} onClick={()=>setBasemapMode(m)}>{m==="dark"?"Dark":m==="osm"?"OSM":"None"}</button>
                ))}
              </div>
              <div className="btn-group mt-xs">
                {(["rgb","elevation","classification","intensity"] as const).map(cs=>(
                  <button key={cs} className={colorScheme===cs?"btn btn-active btn-sm":"btn btn-sm"} onClick={()=>setLidarCS(cs)}>
                    {cs==="rgb"?"RGB":cs==="elevation"?"Elev":cs==="classification"?"Class":"Int"}
                  </button>
                ))}
              </div>
              <div className="btn-group mt-xs">
                <button className="btn btn-sm" onClick={()=>setView("top")}>Top</button>
                <button className="btn btn-sm" onClick={()=>setView("oblique")}>3D</button>
                <button className="btn btn-sm" onClick={()=>setView("north")}>N</button>
              </div>
            </section>
            <div className="divider"/>

            <section className="tool-section">
              <div className="section-header">
                <div className="section-label">Datasets</div>
                <span className="badge">{catalog.length}</span>
              </div>
              <div className="btn-group">
                <button className="btn btn-sm" onClick={loadCatalog}>Refresh</button>
                <button className="btn btn-primary btn-sm" onClick={loadChecked}>Load ({checked.length})</button>
                <button className="btn btn-sm" onClick={()=>{try{lidarRef.current?.flyToPointCloud();}catch{}}}>Zoom</button>
              </div>
              <div className="catalog-actions mt-xs">
                <button className="btn-link" onClick={()=>setChecked(catalog.map(d=>d.id))}>All</button>
                <button className="btn-link" onClick={()=>setChecked([])}>Clear</button>
              </div>
              <div className="dataset-list">
                {catalog.length===0?(<div className="empty-note">Click Refresh to load catalog</div>):
                  catalog.map(ds=>(
                    <label key={ds.id} className={`dataset-item ${selDs===ds.id?"dataset-item-active":""}`}>
                      <input type="checkbox" className="dataset-checkbox" checked={checked.includes(ds.id)} onChange={()=>toggleChecked(ds.id)}/>
                      <div className="dataset-info">
                        <div className="dataset-name">{ds.name??ds.id}</div>
                        <div className="dataset-meta">{ds.point_count?(Number(ds.point_count)/1_000_000).toFixed(1)+"M pts":"-"} · EPSG {ds.display?.epsg??"?"}</div>
                      </div>
                    </label>
                  ))
                }
              </div>
            </section>
            <div className="divider"/>

            <section className="tool-section">
              <div className="section-label">Measure</div>
              <div className="btn-group">
                {(["length","area","volume"] as MeasureType[]).map(t=>(
                  <button key={t} className={msrType===t?"btn btn-active btn-sm":"btn btn-sm"}
                    onClick={()=>{setMsrType(t);clearMsr();}}>
                    {t==="length"?"Length":t==="area"?"Area":"Volume"}
                  </button>
                ))}
              </div>
              <div className="btn-group mt-xs">
                <button className={activeMode==="measure"?"btn btn-active btn-sm":"btn btn-primary btn-sm"}
                  onClick={()=>{setActiveMode("measure");setMsrResult("Click on point cloud...");}}>
                  {activeMode==="measure"?"Active":"Start"}
                </button>
                <button className="btn btn-sm" onClick={undoMsr} disabled={msrPts.length===0}>Undo</button>
                <button className="btn btn-sm" onClick={()=>setActiveMode("none")}>Stop</button>
                <button className="btn btn-sm" onClick={clearMsr}>Clear</button>
              </div>
              <div className="btn-group mt-xs">
                <button className="btn btn-sm" onClick={exportMsrGeoJSON} disabled={msrPts.length<2}>GeoJSON</button>
              </div>
              <div className="msr-meta mt-xs">
                <span className="msr-label">Type:</span>{msrType}&nbsp;
                <span className="msr-label">Pts:</span>{msrPts.length}&nbsp;
                <span className="msr-label">Z:</span>{selDs?"API":"—"}
              </div>
              {msrResult&&<div className="measure-result">{msrResult}</div>}
              {msrPts.length>0&&(
                <div className="measure-pts-table">
                  {msrPts.map((p,i)=>(
                    <div key={i} className="mpt-row">
                      <span className="mpt-idx">#{i+1}</span>
                      <span className="mpt-coord">{p.lon.toFixed(5)},{p.lat.toFixed(5)}</span>
                      <span className="mpt-z">{p.z!=null?`${p.z.toFixed(3)}m`:"—"}</span>
                    </div>
                  ))}
                </div>
              )}
            </section>
            <div className="divider"/>

            <section className="tool-section">
              <div className="section-header">
                <div className="section-label">Railway Analysis</div>
              </div>

              <div className="ra-tool">
                <div className="ra-tool-header">
                  <span className="ra-tool-name">Cross Section</span>
                  <button
                    className={activeMode==="xsection"?"btn btn-active btn-sm":"btn btn-sm"}
                    onClick={()=>{setActiveMode("xsection");setXsPts([]);xsPtsRef.current=[];setXsProfile([]);setMsg("Click 2 points on map...");}}>
                    {activeMode==="xsection"?`${xsPts.length}/2`:"Draw"}
                  </button>
                </div>
                {xsLoading&&<div className="ra-note">Computing...</div>}
                {xsProfile.length>0&&(
                  <>
                    <ElevChart data={xsProfile}/>
                    <div className="btn-group mt-xs">
                      <button className="btn btn-sm" onClick={exportXSCSV}>CSV</button>
                      <button className="btn btn-sm" onClick={()=>{setXsProfile([]);setXsPts([]);}}>Clear</button>
                    </div>
                  </>
                )}
              </div>

              <div className="coming-soon mt-xs">
                <div className="coming-soon-tools">
                  <span>Corridor</span><span>Clearance</span><span>Drawing</span><span>E57</span>
                </div>
                <div className="coming-soon-note">Next steps</div>
              </div>
            </section>
            <div className="divider"/>

            <div className={`status-bar status-${status}`}>
              <span className={`status-dot dot-${status}`}/>
              <span className="status-text">{msg}</span>
            </div>
          </div>
        )}
      </aside>
    </div>
  );
}
"""

path = r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx"
with open(path, "w", encoding="utf-8") as f:
    f.write(tsx.lstrip("\n"))
print("TSX_WRITTEN=OK")
