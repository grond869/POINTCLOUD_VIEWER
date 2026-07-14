import { useEffect, useRef, useState } from "react";
import maplibregl, { Map, type MapMouseEvent } from "maplibre-gl";
import { LidarControl } from "maplibre-gl-lidar";
import { MapboxOverlay } from "@deck.gl/mapbox";
import { ScatterplotLayer, PathLayer } from "@deck.gl/layers";
import * as turf from "@turf/turf";
import "maplibre-gl/dist/maplibre-gl.css";
import "maplibre-gl-lidar/style.css";

const BACKEND = "http://127.0.0.1:8765";
const DEFAULT_COPC = "";
const DEFAULT_BBOX = "";
const MANIFEST    = `${BACKEND}/files/catalog/manifest.json`;

type ViewerStatus = "idle"|"map-ready"|"loading"|"loaded"|"error";
type BasemapMode  = "dark"|"osm"|"none";
type MeasureType  = "length"|"area"|"volume";
type ActiveMode   = "none"|"measure"|"xsection"|"clearance";
interface MP { lon:number; lat:number; z:number|null; }

function calcResult(pts:MP[], type:MeasureType):string {
  if (pts.length<2) return `${pts.length} pt — click on point cloud`;

  if (type==="length") {
    let d2=0,d3=0;
    for (let i=1;i<pts.length;i++){
      const dH=new maplibregl.LngLat(pts[i-1].lon,pts[i-1].lat).distanceTo(new maplibregl.LngLat(pts[i].lon,pts[i].lat));
      d2+=dH;
      const dZ=(pts[i].z??0)-(pts[i-1].z??0);
      d3+=Math.sqrt(dH*dH+dZ*dZ);
    }
    return pts.every(p=>p.z!=null)
      ? `3D: ${d3.toFixed(3)} m  |  2D: ${d2.toFixed(3)} m  |  ${pts.length} pts`
      : `2D: ${d2.toFixed(3)} m  |  ${pts.length} pts  (no Z)`;
  }

  if (pts.length<3) return `${pts.length} pts — need 3+ for ${type}`;
  if (!pts.every(p=>p.z!=null)) return `Need Z values for 3D ${type}`;

  // Local meter coordinates.
  const lat0=pts.reduce((s,p)=>s+p.lat,0)/pts.length;
  const lon0=pts.reduce((s,p)=>s+p.lon,0)/pts.length;
  const R=6378137;
  const cosLat=Math.cos(lat0*Math.PI/180);

  const p3=pts.map(p=>([
    (p.lon-lon0)*Math.PI/180*R*cosLat,
    (p.lat-lat0)*Math.PI/180*R,
    p.z as number
  ]) as [number,number,number]);

  const sub=(a:[number,number,number],b:[number,number,number]):[number,number,number]=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
  const cross=(a:[number,number,number],b:[number,number,number]):[number,number,number]=>[
    a[1]*b[2]-a[2]*b[1],
    a[2]*b[0]-a[0]*b[2],
    a[0]*b[1]-a[1]*b[0]
  ];
  const norm=(a:[number,number,number])=>Math.sqrt(a[0]*a[0]+a[1]*a[1]+a[2]*a[2]);

  // 3D polygon surface area by fan triangulation.
  let area3d=0;
  for(let i=1;i<p3.length-1;i++){
    area3d += 0.5 * norm(cross(sub(p3[i],p3[0]), sub(p3[i+1],p3[0])));
  }

  if (type==="area") return `3D Area: ${area3d.toFixed(2)} m²`;

  const zVals=p3.map(p=>p[2]);
  const dZ=Math.max(...zVals)-Math.min(...zVals);

  // Still estimate only. True volume needs base plane/TIN.
  return `3D Area: ${area3d.toFixed(2)} m²  |  dZ: ${dZ.toFixed(3)} m  |  Est.Vol: ${(area3d*dZ).toFixed(2)} m³`;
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
  const clrMarkersRef=useRef<maplibregl.Marker[]>([]);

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
  const [xsLine,setXsLine]=useState<{lon:number,lat:number}[]>([]);
  const [xsProfile,setXsProfile]=useState<{d:number,z:number}[]>([]);
  const [xsLoading,setXsLoading]=useState(false);
  const [clrPts,setClrPts]=useState<MP[]>([]);
  const [clrResult,setClrResult]=useState<any|null>(null);
  const [clrLoading,setClrLoading]=useState(false);

  const activeModeRef=useRef<ActiveMode>("none");
  const lidarPickRef=useRef<any>(null);
  const msrTypeRef=useRef<MeasureType>("length");
  const selDsRef=useRef("");
  const xsPtsRef=useRef<{lon:number,lat:number}[]>([]);
  const clrPtsRef=useRef<MP[]>([]);
  useEffect(()=>{activeModeRef.current=activeMode;},[activeMode]);
  useEffect(()=>{msrTypeRef.current=msrType;},[msrType]);
  useEffect(()=>{selDsRef.current=selDs;},[selDs]);
  useEffect(()=>{xsPtsRef.current=xsPts;},[xsPts]);
  useEffect(()=>{clrPtsRef.current=clrPts;},[clrPts]);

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
      basemapIdsRef.current=(map.getStyle().layers ?? []).map((l:any)=>l.id);
      map.addSource("osm-src",{type:"raster",tiles:["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],tileSize:256});
      map.addLayer({id:"osm-layer",type:"raster",source:"osm-src",layout:{visibility:"none"},paint:{"raster-opacity":1}});
      const lidar=new LidarControl({title:"LiDAR",collapsed:true,pointSize:0.8,colorScheme:"rgb",
        pickable:true,autoZoom:false,pointBudget:1_500_000,streamingPointBudget:8_000_000,copcLoadingMode:"dynamic"});

      // Bridge real maplibre-gl-lidar picked point into our Measure tool.
      // Point Info is generated from _handlePointHover(info2), where info2 has real LiDAR lon/lat/elevation.
      const originalLidarHover=(lidar as any)._handlePointHover?.bind(lidar);
      if(originalLidarHover){
        (lidar as any)._handlePointHover=(info2:any)=>{
          if(!info2){
            lidarPickRef.current=null;
            return originalLidarHover(info2);
          }

          if(Number.isFinite(Number(info2.longitude)) && Number.isFinite(Number(info2.latitude)) && Number.isFinite(Number(info2.elevation))){
            lidarPickRef.current={
              lon:Number(info2.longitude),
              lat:Number(info2.latitude),
              z:Number(info2.elevation),
              x:Number(info2.x),
              y:Number(info2.y),
              t:performance.now()
            };
          }else{
            lidarPickRef.current=null;
          }

          return originalLidarHover(info2);
        };
      }
      lidar.on("loadstart",()=>{setStatus("loading");setMsg("Loading...");});
      lidar.on("load",()=>{setStatus("loaded");setMsg("Loaded");});
      lidar.on("loaderror",()=>{setStatus("error");setMsg("Load failed.");});
      map.addControl(lidar,"top-right");

      // Measurement overlay must be added after LiDAR so it renders above point cloud.
      const deck=new MapboxOverlay({interleaved:false,layers:[]});
      map.addControl(deck as unknown as maplibregl.IControl);
      deckRef.current=deck;
      mapRef.current=map; lidarRef.current=lidar;
      const dynSize=()=>{
        const z=map.getZoom();let s=0.045;
        if(z<8)s=0.025;else if(z<10)s=0.04;else if(z<12)s=0.065;
        else if(z<14)s=0.11;else if(z<16)s=0.22;else if(z<18)s=0.45;else s=0.75;
        lidar.setPointSize(s);
      };
      dynSize();map.on("zoomend",dynSize);
      setStatus("map-ready");setMsg("Map ready.");
      
      let preferred:any=null;
      try{
        const mr=await fetch(MANIFEST);const mj=await mr.json();const dss=mj.datasets??[];
        setCatalog(dss);
        preferred=
          dss.find((d:any)=>d?.nearest_sample?.available===true)
          || dss[0];

        if(preferred){
          setSelDs(preferred.id);
          selDsRef.current=preferred.id;

          setChecked([preferred.id]);

          if(preferred?.qa?.bbox_geojson_url){
            setBboxUrl(preferred.qa.bbox_geojson_url);
          }
        }

        setMsg(
          `Catalog: ${dss.length} datasets | Active: ${preferred?.id??"-"}`
        );
      }catch{}
      // Startup auto-load disabled for faster initial map/catalog load.
      // User will load selected COPC dataset manually from the Datasets panel.
      setStatus("map-ready");
    });
    return()=>{deckRef.current=null;mapRef.current?.remove();mapRef.current=null;};
  },[]);

  // deck.gl measurement layers
  useEffect(()=>{
    const deck=deckRef.current; if(!deck) return;
    const valid=msrPts.filter(p=>p.z!=null);
    const layers:any[]=[];

    // No visual Z lift. Measurement marker/line must stay on exact picked LiDAR point.
    const zLift=0.0;
    const pos=(p:any):[number,number,number]=>[Number(p.lon),Number(p.lat),Number(p.z??0)+zLift];

    if(msrPts.length>0){
      layers.push(new ScatterplotLayer({
        id:"msr-pick-ring",
        data:msrPts,
        getPosition:(p:any)=>pos(p),
        radiusUnits:"pixels",
        getRadius:0.1,
        radiusMinPixels:0.1,
        radiusMaxPixels:0.25,
        filled:false,
        getFillColor:[249,115,22,0],
        stroked:true,
        getLineColor:[249,115,22,255],
        lineWidthMinPixels:0.35,
        parameters:{
          depthTest:false,
          depthMask:false
        },
      }));
    }

    if(valid.length>=2&&msrType==="length"){
      layers.push(new PathLayer({
        id:"msr-line",
        data:[{path:valid.map((p:any)=>pos(p))}],
        getPath:(d:any)=>d.path,
        getColor:[249,115,22,255],
        getWidth:1.25,
        widthUnits:"pixels",
        widthMinPixels:1,
        widthMaxPixels:2,
        capRounded:false,
        jointRounded:false,
        parameters:{
          depthTest:false,
          depthMask:false
        },
      }));
    }

    if(valid.length>=3&&msrType!=="length"){
      const ring=[...valid.map((p:any)=>pos(p)),pos(valid[0])];
      layers.push(new PathLayer({
        id:"msr-poly",
        data:[{path:ring}],
        getPath:(d:any)=>d.path,
        getColor:[249,115,22,255],
        getWidth:1.25,
        widthUnits:"pixels",
        widthMinPixels:1,
        widthMaxPixels:2,
        capRounded:false,
        jointRounded:false,
        parameters:{
          depthTest:false,
          depthMask:false
        },
      }));
    }

    const xsDraw=(xsPts.length>0?xsPts:xsLine);

    if(xsDraw.length>0){
      layers.push(new ScatterplotLayer({
        id:"xs-pick-ring",
        data:xsDraw,
        getPosition:(p:any)=>[p.lon,p.lat,0],
        radiusUnits:"pixels",
        getRadius:0.1,
        radiusMinPixels:0.1,
        radiusMaxPixels:0.25,
        filled:false,
        getFillColor:[56,189,248,0],
        stroked:true,
        getLineColor:[56,189,248,255],
        lineWidthMinPixels:0.35,
        parameters:{depthTest:false,depthMask:false}
      }));
    }

    if(xsDraw.length>=2){
      layers.push(new PathLayer({
        id:"xs-line",
        data:[{path:xsDraw.map((p:any)=>[p.lon,p.lat,0])}],
        getPath:(d:any)=>d.path,
        getColor:[56,189,248,255],
        widthUnits:"pixels",
        getWidth:1,
        widthMinPixels:1,
        parameters:{depthTest:false,depthMask:false}
      }));
    }
    const clrValid=clrPts.filter((p:any)=>p.z!=null);

    if(clrValid.length>0){
      layers.push(new ScatterplotLayer({
        id:"clr-pick-ring",
        data:clrValid,
        getPosition:(p:any)=>pos(p),
        radiusUnits:"pixels",
        getRadius:0.1,
        radiusMinPixels:0.1,
        radiusMaxPixels:0.25,
        filled:false,
        getFillColor:[239,68,68,0],
        stroked:true,
        getLineColor:[239,68,68,255],
        lineWidthMinPixels:0.35,
        parameters:{depthTest:false,depthMask:false}
      }));
    }

    if(clrValid.length>=2){
      layers.push(new PathLayer({
        id:"clr-line",
        data:[{path:clrValid.map((p:any)=>pos(p))}],
        getPath:(d:any)=>d.path,
        getColor:[239,68,68,255],
        widthUnits:"pixels",
        getWidth:2,
        widthMinPixels:2,
        parameters:{depthTest:false,depthMask:false}
      }));
    }
    const clrViolations=(clrResult?.violations??[]).filter((v:any)=>
      Number.isFinite(Number(v.lon)) &&
      Number.isFinite(Number(v.lat)) &&
      Number.isFinite(Number(v.z))
    );

    if(clrViolations.length>0){
      layers.push(new ScatterplotLayer({
        id:"clr-violation-points",
        data:clrViolations,
        getPosition:(v:any)=>[Number(v.lon),Number(v.lat),Number(v.z)],
        radiusUnits:"pixels",
        getRadius:0.45,
        radiusMinPixels:0.45,
        radiusMaxPixels:0.45,
        filled:true,
        getFillColor:[255,0,0,230],
        stroked:false,
        parameters:{depthTest:false,depthMask:false}
      }));
    }
    deck.setProps({layers});
  },[msrPts,msrType,clrPts,xsPts,xsLine,clrResult]);
  // Exact LiDAR point click from patched maplibre-gl-lidar/deck.gl PointCloudLayer
  useEffect(()=>{
    const onExactPointClick=(ev:any)=>{
      const mode=activeModeRef.current;
      if(mode!=="measure" && mode!=="clearance") return;

      const p=ev.detail;
      if(!p) return;

      const lon=Number(p.longitude);
      const lat=Number(p.latitude);
      const z=Number(p.elevation);

      if(!Number.isFinite(lon)||!Number.isFinite(lat)||!Number.isFinite(z)){
        setMsg("Invalid LiDAR point click.");
        return;
      }

      if(mode==="clearance"){
        setClrPts(prev=>{
          if(prev.length>=2) return prev;

          const next=[...prev,{lon,lat,z}];
          clrPtsRef.current=next;
          setMsg(`Clearance LiDAR point ${next.length}/2 picked.`);

          if(next.length===2){
            setActiveMode("none");
            doFetchClearance(next[0],next[1]);
          }

          return next;
        });
        return;
      }

      setMsrPts(prev=>{
        const curType=msrTypeRef.current;

        if(curType!=="length"){
          for(const q of prev){
            const dxy=new maplibregl.LngLat(q.lon,q.lat).distanceTo(new maplibregl.LngLat(lon,lat));
            if(dxy<0.15){
              setMsg("Rejected: area/volume point too close to an existing XY point. Pick a different footprint vertex.");
              return prev;
            }
          }
        }

        const next=[...prev,{lon,lat,z}];
        setMsrResult(calcResult(next,curType));
        return next;
      });

      setMsg(`Picked exact LiDAR point: X ${lon.toFixed(6)}, Y ${lat.toFixed(6)}, Z ${z.toFixed(2)} m`);
    };

    window.addEventListener("maplibre-gl-lidar:pointclick",onExactPointClick as EventListener);
    return()=>window.removeEventListener("maplibre-gl-lidar:pointclick",onExactPointClick as EventListener);
  },[]);

  // Map click handler: only Cross Section uses ground/map click.
  useEffect(()=>{
    const map=mapRef.current; if(!map) return;

    const canvas=map.getCanvas();
    const container=map.getContainer();

    if(activeMode==="measure"||activeMode==="xsection"||activeMode==="clearance"){
      canvas.style.cursor="crosshair";
      container.style.cursor="crosshair";
      try{map.dragPan.disable();}catch{}
    }else{
      canvas.style.cursor="grab";
      container.style.cursor="grab";
      try{map.dragPan.enable();}catch{}
    }

    const onClick=async(e:MapMouseEvent)=>{
      const mode=activeModeRef.current;

      if(mode==="measure") return;
      if(mode==="clearance") return;

      if(mode==="xsection"){
        const lon=e.lngLat.lng;
        const lat=e.lngLat.lat;
        const cur=xsPtsRef.current;
        const next=[...cur,{lon,lat}];
        xsPtsRef.current=next;
        setXsPts(next);

        if(next.length===2){
          xsMarkersRef.current.forEach(m=>m.remove());
          xsMarkersRef.current=[];
          setActiveMode("none");
          setXsLine(next);
          xsPtsRef.current=[];
          setXsPts([]);
          doFetchXS(next[0],next[1]);
        }
      }
    };

    map.on("click",onClick);

    return()=>{
      map.off("click",onClick);
      canvas.style.cursor="";
      container.style.cursor="";
      try{map.dragPan.enable();}catch{}
    };
  },[activeMode]);
  const doFetchXS=async(p1:{lon:number,lat:number},p2:{lon:number,lat:number})=>{
    const dsId=selDsRef.current;
    if(!dsId){setMsg("Select and load a dataset first (for Z data)");return;}
    setXsLoading(true);
    try{
      const url=`${BACKEND}/cross_section?dataset_id=${dsId}&lon1=${p1.lon}&lat1=${p1.lat}&lon2=${p2.lon}&lat2=${p2.lat}`;
      const r=await fetch(url);if(!r.ok) throw new Error();
      const data=await r.json();
      const rawProfile = Array.isArray(data.profile) ? data.profile : [];
      const profile = rawProfile
        .map((p:any)=>({
          d:Number(p.d ?? p.distance_m ?? p.distance ?? 0),
          z:Number(p.z ?? p.avg_z ?? p.mean_z ?? p.ground_z ?? p.max_z)
        }))
        .filter((p:any)=>Number.isFinite(p.d) && Number.isFinite(p.z));

      setXsProfile(profile);
      setMsg(`XSection: ${Number(data.line_length_m ?? 0).toFixed(0)}m | ${data.points_used ?? 0} pts | profile ${profile.length}`);
    }catch{setMsg("Cross section failed. Load a dataset first.");}
    setXsLoading(false);
  };

  const doFetchClearance=async(p1:{lon:number,lat:number},p2:{lon:number,lat:number})=>{
    const dsId=selDsRef.current;
    if(!dsId){setMsg("Select and load a dataset first.");return;}
    setClrLoading(true);
    try{
      const url=`${BACKEND}/clearance?dataset_id=${dsId}&lon1=${p1.lon}&lat1=${p1.lat}&lon2=${p2.lon}&lat2=${p2.lat}&corridor_width_m=10&clearance_half_width_m=0.50&clearance_height_m=5.5&min_obstacle_height_m=2.0&bins=120`;
      const r=await fetch(url);if(!r.ok) throw new Error();
      const data=await r.json();
      setClrResult(data);
      setMsg(`Clearance ${data.status}: ${data.message ?? `${data.violation_count} violations | ${data.line_length_m.toFixed(0)}m`}`);
    }catch{
      setMsg("Clearance failed. Load a dataset first.");
    }
    setClrLoading(false);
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
      try{await lidar.loadPointCloud(ds.display.url,{loadingMode:datasets.length===1?"full":"dynamic"});ok.push(ds.id);}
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

  const exportMsrCSV=()=>{
    if(!msrPts.length) return;

    const esc=(v:any)=>{
      const s=String(v ?? "");
      return /[",\n\r]/.test(s) ? `"${s.replace(/"/g,'""')}"` : s;
    };

    const rows = [
      ["idx","measure_type","lon","lat","z_m","dataset_id","result"]
    ];

    msrPts.forEach((p,i)=>{
      rows.push([
        String(i+1),
        msrType,
        p.lon.toFixed(8),
        p.lat.toFixed(8),
        p.z!=null ? p.z.toFixed(3) : "",
        selDs || "",
        msrResult || ""
      ]);
    });

    const csv = rows.map(r=>r.map(esc).join(",")).join("\n");
    const blob = new Blob(["\uFEFF"+csv], {type:"text/csv;charset=utf-8"});
    const a=document.createElement("a");
    a.href=URL.createObjectURL(blob);
    a.download="msr_"+msrType+"_"+Date.now()+".csv";
    a.click();
    URL.revokeObjectURL(a.href);
  };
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

  const exportClearanceCSV=()=>{
    if(!clrResult) return;
    const rows = [["row_type","status","line_length_m","d_m","ground_z","max_z","points","violation_points","offset_m","z_m","relative_height_m","lon","lat"]];
    (clrResult.profile??[]).forEach((p:any)=>{
      rows.push(["profile",clrResult.status,clrResult.line_length_m,p.d,p.ground_z,p.max_z,p.points,p.violation_points,"","","","",""]);
    });
    (clrResult.violations??[]).forEach((v:any)=>{
      rows.push(["violation",clrResult.status,clrResult.line_length_m,v.d,"","","","",v.offset_m,v.z,v.relative_height_m,v.lon,v.lat]);
    });
    const csv=rows.map(r=>r.map((v:any)=>String(v??"")).join(",")).join("\n");
    const blob=new Blob(["\uFEFF"+csv],{type:"text/csv;charset=utf-8"});
    const a=document.createElement("a");
    a.href=URL.createObjectURL(blob);
    a.download=`clearance_${Date.now()}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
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
                <button className="btn btn-sm" onClick={exportMsrCSV} disabled={msrPts.length===0}>CSV</button>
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
                      <button className="btn btn-sm" onClick={()=>{setXsProfile([]);setXsPts([]);setXsLine([]);}}>Clear</button>
                    </div>
                  </>
                )}
              </div>
              <div className="ra-tool mt-xs">
                <div className="ra-tool-header">
                  <span className="ra-tool-name">Clearance</span>
                  <button
                    className={activeMode==="clearance"?"btn btn-active btn-sm":"btn btn-sm"}
                    onClick={()=>{setActiveMode("clearance");setClrPts([]);clrPtsRef.current=[];setClrResult(null);setMsg("Click 2 points for clearance corridor...");}}>
                    {clrPts.length>0?`${Math.min(clrPts.length,2)}/2`:"Draw"}
                  </button>
                </div>

                {clrLoading&&<div className="ra-note">Computing clearance...</div>}

                {clrResult&&(
                  <>
                    <div className="ra-note">
                      <b>{clrResult.status}</b> | Line: {Number(clrResult.line_length_m).toFixed(1)} m | Points: {clrResult.points_used} | Violations: {clrResult.violation_count}
                      {clrResult.message&&<><br />{clrResult.message}</>}
                    </div>
                    <div className="btn-group mt-xs">
                      <button className="btn btn-sm" onClick={exportClearanceCSV}>CSV</button>
                      <button className="btn btn-sm" onClick={()=>{setClrResult(null);clrPtsRef.current=[];setClrPts([]);}}>Clear</button>
                    </div>
                  </>
                )}
              </div>

              <div className="coming-soon mt-xs">
                <div className="coming-soon-tools">
                  <span>Corridor</span><span>Drawing</span><span>E57</span>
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
