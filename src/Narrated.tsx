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
  const groupStart = Math.floor(Math.max(0, last) / 4) * 4;
  const group = words.slice(groupStart, groupStart + 4);
  return (
    <AbsoluteFill style={{backgroundColor: "#101827", color: "white", fontFamily: "sans-serif", padding: 96}}>
      {words.length > 0 && <Audio src={staticFile("narration.wav")} />}
      <div style={{fontSize: 70, fontWeight: 900, marginTop: 180}}>RankRush</div>
      <div style={{fontSize: 38, color: "#a7b3c6", marginTop: 20}}>Voice test · {voice}</div>
      <div style={{position: "absolute", top: 850, left: 90, right: 150, textAlign: "center", lineHeight: 1.3, fontSize: 84, fontWeight: 800}}>
        {group.map((word, index) => (
          <span key={groupStart + index} style={{color: active === groupStart + index ? "#facc15" : "#ffffff", display: "inline", marginRight: 18}}>
            {word.text}
          </span>
        ))}
      </div>
    </AbsoluteFill>
  );
};
