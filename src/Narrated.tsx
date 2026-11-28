import React from "react";
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from "remotion";

export type NarrationProps = {
  words: {text: string; start: number; end: number}[];
  durationInFrames: number;
  language: string;
  voice: string;
};

export const Narrated: React.FC<NarrationProps> = ({words, voice}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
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
      <div style={{fontSize: 70, fontWeight: 900, marginTop: 180}}>RankRush</div>
      <div style={{fontSize: 38, color: "#a7b3c6", marginTop: 20}}>Voice test · {voice}</div>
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
