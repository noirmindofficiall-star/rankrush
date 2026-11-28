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

export const CountryMap: React.FC<{country: string; accent: string; shade: string}> = ({country, accent, shade}) => {
  const {width, height} = useVideoConfig();
  const frame = useCurrentFrame();
  const selected = countries.find(item => String(item.id).padStart(3, "0") === country);
  if (!selected) throw new Error("Country code not available in Natural Earth: " + country);
  const projection = geoNaturalEarth1().fitExtent([[50, height * .20], [width - 50, height * .65]], {type: "Sphere"});
  const path = geoPath(projection);
  const [x, y] = path.centroid(selected);
  const zoom = interpolate(frame, [0, 60], [1, 1.65], {extrapolateRight: "clamp"});
  return (
    <AbsoluteFill style={{background: shade, overflow: "hidden"}}>
      <AbsoluteFill style={{background: "radial-gradient(ellipse at center, #22364A, transparent 75%)"}} />
      <AbsoluteFill style={{transform: `scale(${zoom})`, transformOrigin: `${x}px ${y}px`}}>
        <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height}>
          {countries.map((item, index) => <path key={index} d={path(item) ?? ""} fill={item === selected ? accent : "#4E6175"} stroke={shade} strokeWidth={1.3} />)}
          <circle cx={x} cy={y} r={8} fill="white" stroke={accent} strokeWidth={5} />
        </svg>
        <div style={{position: "absolute", left: x - 50, top: y - 50}}><Pulse size={100} /></div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
