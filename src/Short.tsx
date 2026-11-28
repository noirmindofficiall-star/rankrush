import React from "react";
import {
  AbsoluteFill,
  Easing,
  Sequence,
  interpolate,
  useCurrentFrame,
} from "remotion";

type CardProps = {
  rank: number;
  title: string;
  color: string;
};

const Card: React.FC<CardProps> = ({ rank, title, color }) => {
  const frame = useCurrentFrame();

  return (
    <AbsoluteFill
      style={{
        backgroundColor: color,
        justifyContent: "center",
        alignItems: "center",
        color: "white",
        fontFamily: "sans-serif",
        paddingLeft: 80,
        paddingRight: 80,
      }}
    >
      <div
        style={{
          fontSize: 420,
          fontWeight: 900,
          lineHeight: 1,
          opacity: interpolate(frame, [0, 8], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
          scale: interpolate(frame, [0, 14], [0.6, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.16, 1, 0.3, 1),
          }),
        }}
      >
        {"#" + rank}
      </div>
      <div
        style={{
          fontSize: 96,
          fontWeight: 700,
          marginTop: 40,
          textAlign: "center",
          opacity: interpolate(frame, [6, 16], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
        }}
      >
        {title}
      </div>
    </AbsoluteFill>
  );
};

export const Short: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <Sequence from={0} durationInFrames={60}>
        <Card rank={3} title="RankRush test" color="#1d4ed8" />
      </Sequence>
      <Sequence from={60} durationInFrames={60}>
        <Card rank={2} title="Vertical 9:16" color="#be123c" />
      </Sequence>
      <Sequence from={120} durationInFrames={60}>
        <Card rank={1} title="Render OK" color="#15803d" />
      </Sequence>
    </AbsoluteFill>
  );
};
