import React from "react";
import { Composition } from "remotion";
import { Short } from "./Short";
import { Narrated, NarrationProps } from "./Narrated";

const defaults: NarrationProps = {words: [], durationInFrames: 180, language: "en", voice: "am_michael"};

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="Short" component={Short} durationInFrames={180} fps={30} width={1080} height={1920} />
    <Composition id="Narrated" component={Narrated} defaultProps={defaults}
      calculateMetadata={({props}) => ({durationInFrames: props.durationInFrames, width: props.format === "16:9" ? 1920 : 1080, height: props.format === "16:9" ? 1080 : 1920})}
      durationInFrames={180} fps={30} width={1080} height={1920} />
  </>
);
