import React from "react";
import {AbsoluteFill, Audio, Img, Video, Sequence, staticFile, useCurrentFrame, useVideoConfig} from "remotion";

type Scene = {
  start: number;
  kind: "image" | "video" | "fallback";
  file?: string;
  label: string;
  author?: string;
  provider?: string;
};

export type NarrationProps = {
  words: {text: string; start: number; end: number}[];
  durationInFrames: number;
  language: string;
  voice: string;
  scenes?: Scene[];
};

export const Narrated: React.FC<NarrationProps> = ({words, voice, scenes = []}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const seconds = frame / fps;
  const active = words.findIndex(word => seconds >= word.start && seconds < word.end);
  const last = words.reduce((index, word, i) => word.start <= seconds ? i : index, -1);
  // Keep caption groups short and stable while highlighting the spoken word.
  const groups: {start: number; end: number}[] = [];
  let start = 0;
  for (let index = 0; index < words.length; index++) {
    const word = words[index];
    const length = words.slice(start, index + 1).map(item => item.text).join(" ").length;
    if (index > start && (length > 26 || index - start >= 4 ||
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

  return (
    <AbsoluteFill style={{backgroundColor: "#101827", color: "white", fontFamily: "Arial, sans-serif", padding: 96}}>
      {words.length > 0 && <Audio src={staticFile("narration.wav")} />}
      {scenes.map((scene, index) => {
        const from = Math.floor(scene.start * fps);
        const end = index + 1 < scenes.length ? Math.floor(scenes[index + 1].start * fps) : durationInFrames;
        if (end <= from) return null;
        return (
          <Sequence key={index} from={from} durationInFrames={end - from}>
            <AbsoluteFill style={{background: "linear-gradient(160deg, #162f43, #101827 80%)"}}>
              <div style={{position: "absolute", top: 270, left: 0, right: 0, height: 850,
                display: "flex", alignItems: "center", justifyContent: "center", overflow: "hidden"}}>
                {scene.kind === "video" && scene.file && <Video src={staticFile(scene.file)} muted loop style={{width: "100%", height: "100%", objectFit: "contain"}} />}
                {scene.kind === "image" && scene.file && <Img src={staticFile(scene.file)} style={{width: "100%", height: "100%", objectFit: "contain"}} />}
                {scene.kind === "fallback" && <div style={{color: "white", fontSize: 100, fontWeight: 900, textAlign: "center", padding: 100}}>{scene.label}</div>}
              </div>
              <div style={{position: "absolute", bottom: 330, left: 130, right: 130, textAlign: "center", fontSize: 26, color: "#b3c0d1"}}>
                {scene.kind !== "fallback" && scene.provider ? `${scene.provider} · ${scene.author ?? ""}` : ""}
              </div>
            </AbsoluteFill>
          </Sequence>
        );
      })}
      <div style={{position: "absolute", top: 276, left: 96, fontSize: 70, fontWeight: 900, ...(scenes.length ? {top: 140} : {})}}>RankRush</div>
      {!scenes.length && <div style={{position: "absolute", top: 372, left: 96, fontSize: 38, color: "#a7b3c6"}}>Voice test · {voice}</div>}
      {visible && current && (
        <div style={{
          position: "absolute", left: 140, right: 140, top: 1190,
          height: 220, display: "flex", alignItems: "center", justifyContent: "center",
          boxSizing: "border-box", padding: 16,
        }}>
          <div style={{
            display: "flex", flexWrap: "wrap", justifyContent: "center",
            alignItems: "baseline", gap: "6px 18px", width: "100%", minWidth: 0,
            fontSize: 76, lineHeight: 1.12, fontWeight: 800, textAlign: "center",
            textShadow: "0 3px 8px rgba(0,0,0,0.95)",
          }}>
            {group.map((word, index) => (
              <span key={current.start + index} style={{
                display: "block", maxWidth: "100%", minWidth: 0, overflowWrap: "anywhere",
                color: active === current.start + index ? "#facc15" : "#ffffff",
              }}>
                {word.text}
              </span>
            ))}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
