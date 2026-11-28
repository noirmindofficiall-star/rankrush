import React from "react";
import {AbsoluteFill, Audio, Img, Video, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from "remotion";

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
  audioFile?: string;
};

export const Narrated: React.FC<NarrationProps> = ({words, voice, scenes = [], audioFile = "narration.wav"}) => {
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
      {words.length > 0 && <Audio src={staticFile(audioFile)} />}
      {scenes.map((scene, index) => {
        const from = Math.floor(scene.start * fps);
        const end = index + 1 < scenes.length ? Math.floor(scenes[index + 1].start * fps) : durationInFrames;
        if (end <= from) return null;
        const local = Math.max(0, frame - from);
        const zoom = interpolate(local, [0, end - from], [1, 1.09], {extrapolateRight: "clamp"});
        const sceneRank = scenes.length - index;
        const firstSentence = words.find(word => /[.!?]$/.test(word.text));
        const intro = index === 0 && seconds < (firstSentence?.end ?? 0);
        return (
          <Sequence key={index} from={from} durationInFrames={end - from}>
            <AbsoluteFill style={{background: "#080e19", overflow: "hidden"}}>
              {scene.kind === "video" && scene.file && (
                <Video src={staticFile(scene.file)} muted loop style={{width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})`}} />
              )}
              {scene.kind === "image" && scene.file && (
                <Img src={staticFile(scene.file)} style={{width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})`}} />
              )}
              {scene.kind === "fallback" && (
                <AbsoluteFill style={{background: "linear-gradient(160deg, #243a52, #101827)", alignItems: "center", justifyContent: "center"}}>
                  <div style={{fontSize: 90, fontWeight: 900, textAlign: "center", padding: 90}}>{scene.label}</div>
                </AbsoluteFill>
              )}
              <AbsoluteFill style={{background: "linear-gradient(180deg, rgba(0,0,0,.62) 0%, rgba(0,0,0,.16) 20%, transparent 36%, transparent 48%, rgba(0,0,0,.42) 68%, rgba(0,0,0,.18) 100%)"}} />
              <div style={{position: "absolute", top: 160, left: 90, right: 90, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 30}}>
                <div style={{fontSize: 110, lineHeight: 1, fontWeight: 900, color: "#ffda42", letterSpacing: -7, textShadow: "0 2px 10px #000"}}>
                  {intro ? scenes.length : "#" + sceneRank}
                </div>
                <div style={{flex: 1, fontSize: intro ? 56 : 58, lineHeight: 1.05, fontWeight: 900, textAlign: "right", textShadow: "0 2px 10px #000", textTransform: "uppercase", overflowWrap: "anywhere"}}>
                  {intro ? (words[0]?.text ? words.slice(1, 3).map(w => w.text).join(" ") : "") : scene.label}
                </div>
              </div>
              <div style={{position: "absolute", top: 1138, left: 90, right: 90, height: 5, display: "flex", gap: 8}}>
                {scenes.map((_, slot) => <div key={slot} style={{flex: 1, borderRadius: 3, background: slot <= index ? "#ffda42" : "rgba(255,255,255,.18)"}} />)}
              </div>
            </AbsoluteFill>
          </Sequence>
        );
      })}
      {scenes.length > 0 ? (
        <div style={{position: "absolute", top: 95, left: 90, fontSize: 42, fontWeight: 900, letterSpacing: -1.5, textShadow: "0 2px 8px #000"}}>Rank<span style={{color: "#ffda42"}}>Rush</span></div>
      ) : (
        <>
          <div style={{fontSize: 70, fontWeight: 900, marginTop: 180}}>RankRush</div>
          <div style={{fontSize: 38, color: "#a7b3c6", marginTop: 20}}>Voice test · {voice}</div>
        </>
      )}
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
            textShadow: "0 2px 6px #000, 0 0 12px #000, 0 3px 14px #000",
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
