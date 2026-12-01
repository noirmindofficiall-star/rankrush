import React from "react";
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from "remotion";
import {Lottie} from "@remotion/lottie";
import {geoNaturalEarth1, geoPath} from "d3-geo";
import {feature} from "topojson-client";
import type {Topology, GeometryCollection} from "topojson-specification";
import atlas from "world-atlas/countries-110m.json";

const topology = atlas as unknown as Topology<{countries: GeometryCollection}>;
const countries = feature(topology, topology.objects.countries).features;

// Original vector animation authored for RankRush. No third-party artwork.
const pulse = {
  v: "5.12.2", fr: 30, ip: 0, op: 30, w: 120, h: 120, nm: "RankRush pulse", ddd: 0,
  assets: [],
  layers: [{
    ddd: 0, ind: 1, ty: 4, nm: "Ring", sr: 1,
    ks: {
      o: {a: 1, k: [{t: 0, s: [100], e: [0], i: {x: [0.7], y: [1]}, o: {x: [0.3], y: [0]}}, {t: 29, s: [0]}]},
      r: {a: 0, k: 0}, p: {a: 0, k: [60, 60, 0]}, a: {a: 0, k: [0, 0, 0]},
      s: {a: 1, k: [{t: 0, s: [30, 30, 100], e: [115, 115, 100], i: {x: [0.7], y: [1]}, o: {x: [0.3], y: [0]}}, {t: 29, s: [115, 115, 100]}]},
    },
    shapes: [
      {ty: "el", p: {a: 0, k: [0, 0]}, s: {a: 0, k: [80, 80]}, nm: "Ellipse"},
      {ty: "st", c: {a: 0, k: [1, 1, 1, 1]}, o: {a: 0, k: 100}, w: {a: 0, k: 5}, lc: 2, lj: 2, nm: "Stroke"},
      {ty: "tr", p: {a: 0, k: [0, 0]}, a: {a: 0, k: [0, 0]}, s: {a: 0, k: [100, 100]}, r: {a: 0, k: 0}, o: {a: 0, k: 100}},
    ], ip: 0, op: 30, st: 0, bm: 0,
  }],
};

export const Pulse: React.FC<{size?: number}> = ({size = 100}) => (
  <Lottie animationData={pulse} loop style={{width: size, height: size}} />
);

export const CountryMap: React.FC<{country: string; accent: string; shade: string; route?: [number, number][]; point?: [number, number]; label?: string}> = ({country, accent, shade, route, point, label}) => {
  const {width, height} = useVideoConfig();
  const frame = useCurrentFrame();
  const selected = countries.find(item => String(item.id).padStart(3, "0") === country);
  if (!selected) throw new Error("Country code not available in Natural Earth: " + country);
  const projection = geoNaturalEarth1().fitExtent([[50, height * .20], [width - 50, height * .65]], {type: "Sphere"});
  const path = geoPath(projection);
  const [x, y] = (point && projection(point)) || path.centroid(selected);
  const zoom = interpolate(frame, [0, 60], [1, route ? 1 : 1.65], {extrapolateRight: "clamp"});
  const points = (route ?? []).map(point => projection(point)).filter((point): point is [number, number] => point !== null);
  const progress = interpolate(frame, [0, 55], [0, 1], {extrapolateRight:"clamp"});
  return (
    <AbsoluteFill style={{background: shade, overflow: "hidden"}}>
      <AbsoluteFill style={{background: "radial-gradient(ellipse at center, #22364A, transparent 75%)"}} />
      <AbsoluteFill style={{transform: `scale(${zoom})`, transformOrigin: `${x}px ${y}px`}}>
        <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height}>
          {countries.map((item, index) => <path key={index} d={path(item) ?? ""} fill={item === selected ? accent : "#4E6175"} stroke={shade} strokeWidth={1.3} />)}
          {points.length > 1 && <>
            <polyline points={points.map(p => p.join(",")).join(" ")} fill="none" stroke={accent} strokeWidth={6} strokeLinejoin="round" strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1-progress} />
            {points.map(([px,py], i) => <circle key={i} cx={px} cy={py} r={7} fill={accent} opacity={progress >= i/(points.length-1) ? 1 : 0} />)}
          </>}
          <circle cx={x} cy={y} r={8} fill="white" stroke={accent} strokeWidth={5} />
        </svg>
        <div style={{position: "absolute", left: x - 50, top: y - 50}}><Pulse size={100} /></div>
      </AbsoluteFill>
      {label && <div style={{position: "absolute", left: "10%", right: "10%", bottom: "20%", textAlign: "center", color: "#fff", fontFamily: "Libre Baskerville Variable, Georgia, serif", fontSize: width > height ? 48 : 42, textShadow: "0 2px 8px #000"}}>{label}</div>}
    </AbsoluteFill>
  );
};

export type Graphic = {type: "counter"; title: string; value: number; unit: string} |
  {type: "bars"; title: string; items: {label: string; value: number}[]} |
  {type: "timeline"; title: string; items: {label: string}[]};

export const EditorialGraphic: React.FC<{graphic: Graphic; accent: string; shade: string}> = ({graphic, accent, shade}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const progress = interpolate(frame, [0, 36], [0, 1], {extrapolateRight: "clamp"});
  const wide = width > height;
  const maximum = graphic.type === "bars" ? Math.max(1, ...graphic.items.map(item => item.value)) : 1;
  return <AbsoluteFill style={{justifyContent:"center", padding:wide ? 230 : 90, pointerEvents:"none"}}>
    <div style={{background:shade+"ee", border:`2px solid ${accent}`, borderRadius:24, padding:wide ? 48 : 36, opacity:Math.min(1, progress*3), color:"#fff", fontFamily:"Inter Variable, Arial, sans-serif"}}>
      <div style={{fontSize:wide ? 42 : 38, color:accent, fontWeight:700, marginBottom:30, overflowWrap:"anywhere"}}>{graphic.title}</div>
      {graphic.type === "counter" && <div style={{fontSize:wide ? 100 : 82, fontWeight:800, textAlign:"center", overflowWrap:"anywhere"}}>{new Intl.NumberFormat("en", {maximumFractionDigits:2}).format(graphic.value * progress)} {graphic.unit}</div>}
      {graphic.type === "bars" && graphic.items.map((item,i) => <div key={i} style={{marginBottom:14, fontSize:wide ? 32 : 30}}>
        <div style={{display:"flex", justifyContent:"space-between", gap:20}}><span>{item.label}</span><span>{item.value}</span></div>
        <div style={{height:20, background:"#ffffff20", borderRadius:6, overflow:"hidden", marginTop:6}}><div style={{height:"100%", width:`${100*item.value/maximum*progress}%`, background:accent}} /></div>
      </div>)}
      {graphic.type === "timeline" && graphic.items.map((item,i) => <div key={i} style={{display:"flex", alignItems:"center", gap:20, marginBottom:15, fontSize:wide ? 36 : 32, opacity:Math.min(1, Math.max(0,progress*graphic.items.length-i))}}><div style={{width:18,height:18,borderRadius:20,background:accent,flexShrink:0}}/>{item.label}</div>)}
    </div>
  </AbsoluteFill>;
};
