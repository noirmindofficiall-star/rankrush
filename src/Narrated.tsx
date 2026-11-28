import React from "react";
import {AbsoluteFill, Audio, Img, Video, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from "remotion";
import {Niche, styles} from "./styles";

type Scene = {
  start: number;
  kind: "image" | "video" | "fallback";
  file?: string;
  label: string;
  rank?: number | null;
};

export type NarrationProps = {
  words: {text: string; start: number; end: number}[];
  durationInFrames: number;
  language: string;
  voice: string;
  scenes?: Scene[];
  audioFile?: string;
  niche?: Niche;
  format?: "9:16" | "16:9";
  headline?: string;
  brand?: string;
};

export const Narrated: React.FC<NarrationProps> = ({
  words, voice, scenes = [], audioFile = "narration.wav", niche = "rankings",
  format = "9:16", headline, brand = "RankRush",
}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames, width, height} = useVideoConfig();
  const seconds = frame / fps;
  const style = styles[niche];
  const wide = format === "16:9";
  const ranking = niche === "rankings";
  const active = words.findIndex(word => seconds >= word.start && seconds < word.end);
  const last = words.reduce((index, word, i) => word.start <= seconds ? i : index, -1);
  const groups: {start: number; end: number}[] = [];
  let start = 0;
  for (let index = 0; index < words.length; index++) {
    const word = words[index];
    const length = words.slice(start, index + 1).map(item => item.text).join(" ").length;
    if (index > start && (length > (wide ? 40 : 26) || index - start >= (wide ? 6 : 4) ||
        /[.!?]$/.test(words[index - 1].text) ||
        word.start - words[index - 1].end > 0.55)) {
      groups.push({start, end: index});
      start = index;
    }
  }
  if (words.length > start) groups.push({start, end: words.length});
  const current = groups.find(group => last >= group.start && last < group.end);
  const group = current ? words.slice(current.start, current.end) : [];
  const visible = current && seconds <= words[current.end - 1].end + 0.25;
  const top = wide ? 110 : 160;
  const margin = wide ? 120 : 90;
  const ranks = Math.max(...scenes.map((s, i) => s.rank === undefined ? scenes.length - i : s.rank ?? 0), 0);
  const firstSentence = words.find(word => /[.!?]$/.test(word.text));

  return (
    <AbsoluteFill style={{backgroundColor: style.shade, color: "white", fontFamily: style.font}}>
      {words.length > 0 && <Audio src={staticFile(audioFile)} />}
      {scenes.map((scene, index) => {
        const from = Math.floor(scene.start * fps);
        const end = index + 1 < scenes.length ? Math.floor(scenes[index + 1].start * fps) : durationInFrames;
        if (end <= from) return null;
        const local = Math.max(0, frame - from);
        const zoom = interpolate(local, [0, end - from], [1, 1 + style.zoom], {extrapolateRight: "clamp"});
        const rank = scene.rank === undefined ? scenes.length - index : scene.rank;
        const intro = rank === null || (index === 0 && seconds < (firstSentence?.end ?? 0));
        const title = intro ? headline || words.slice(1, 3).map(w => w.text).join(" ") : scene.label;
        return (
          <Sequence key={index} from={from} durationInFrames={end - from}>
            <AbsoluteFill style={{background: style.shade, overflow: "hidden"}}>
              {scene.kind === "video" && scene.file && (
                <Video src={staticFile(scene.file)} muted loop style={{width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})`}} />
              )}
              {scene.kind === "image" && scene.file && (
                <Img src={staticFile(scene.file)} style={{width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})`}} />
              )}
              {scene.kind === "fallback" && (
                <AbsoluteFill style={{background: `linear-gradient(160deg, ${style.shade}, #101827)`, alignItems: "center", justifyContent: "center"}}>
                  <div style={{fontSize: wide ? 90 : 80, fontWeight: 800, textAlign: "center", padding: margin}}>{scene.label}</div>
                </AbsoluteFill>
              )}
              <AbsoluteFill style={{background: "linear-gradient(180deg, rgba(0,0,0,.66) 0%, rgba(0,0,0,.10) 25%, transparent 45%, rgba(0,0,0,.45) 78%, rgba(0,0,0,.17) 100%)"}} />
              <div style={{position: "absolute", top, left: margin, right: margin, display: "flex",
                alignItems: "center", justifyContent: ranking ? "space-between" : "flex-start", gap: 26}}>
                {ranking && <div style={{fontSize: wide ? 96 : 110, lineHeight: 1, fontWeight: 900,
                    color: style.accent, letterSpacing: -5, textShadow: "0 2px 10px #000"}}>
                  {intro ? ranks : "#" + rank}
                </div>}
                {!ranking && <div style={{width: 9, height: wide ? 70 : 84, borderRadius: 4, backgroundColor: style.accent}} />}
                <div style={{flex: 1, fontSize: wide ? 57 : 54, lineHeight: 1.04, fontWeight: style.weight,
                    textAlign: ranking ? "right" : "left", textTransform: niche === "historia" || niche === "historias_biblicas" ? "none" : "uppercase",
                    overflowWrap: "anywhere", textShadow: "0 3px 12px #000"}}>
                  {title}
                </div>
              </div>
              {ranking && <div style={{position: "absolute", top: wide ? 710 : 1138, left: margin, right: margin, height: 5, display: "flex", gap: 8}}>
                {Array.from({length: ranks}, (_, slot) => <div key={slot} style={{flex: 1, borderRadius: 3, background: slot < ranks - (rank ?? ranks) + 1 ? style.accent : "rgba(255,255,255,.25)"}} />)}
              </div>}
            </AbsoluteFill>
          </Sequence>
        );
      })}
      {scenes.length > 0 && brand ? (
        <div style={{position: "absolute", top: wide ? 52 : 95, left: margin, fontSize: wide ? 34 : 42,
            fontWeight: 900, color: style.accent, textShadow: "0 2px 8px #000"}}>{brand}</div>
      ) : scenes.length === 0 && (
        <div style={{position: "absolute", top: 180, left: margin, fontSize: 65, fontWeight: 900}}>{brand || "Voice test"} · {voice}</div>
      )}
      {visible && current && (
        <div style={{
          position: "absolute", left: wide ? width * 0.14 : 140, right: wide ? width * 0.14 : 140,
          top: wide ? height * 0.69 : 1190, height: wide ? 170 : 220,
          display: "flex", alignItems: "center", justifyContent: "center", boxSizing: "border-box", padding: 16,
        }}>
          <div style={{display: "flex", flexWrap: "wrap", justifyContent: "center", alignItems: "baseline",
            gap: "6px 18px", width: "100%", minWidth: 0, fontFamily: "Arial, sans-serif",
            fontSize: wide ? 66 : 76, lineHeight: 1.12, fontWeight: 800, textAlign: "center",
            textShadow: "0 2px 6px #000, 0 0 12px #000, 0 3px 14px #000"}}>
            {group.map((word, index) => (
              <span key={current.start + index} style={{display: "block", maxWidth: "100%", minWidth: 0,
                overflowWrap: "anywhere", color: active === current.start + index ? style.accent : "#fff"}}>{word.text}</span>
            ))}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
