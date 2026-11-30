import React from "react";
import {AbsoluteFill, Audio, Img, Video, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig, delayRender, continueRender} from "remotion";
import {Niche, styles} from "./styles";
import {CountryMap, Pulse, EditorialGraphic, Graphic} from "./MotionGraphic";
import "@fontsource-variable/inter";
import "@fontsource-variable/oswald";
import "@fontsource-variable/libre-baskerville";

type CaptionMode = "off" | "plain" | "animated" | "highlight" | "selective";

type Scene = {
  start: number;
  kind: "image" | "video" | "fallback" | "map" | "black";
  mapCountry?: string;
  mapPoint?: [number, number];
  mapLabel?: string;
  route?: [number, number][];
  graphic?: Graphic;
  camera?: "still" | "push" | "pull" | "pan" | "depth";
  transition?: "cut" | "fade" | "flash" | "wipe";
  caption?: CaptionMode;
  foregroundFile?: string;
  focalPoint?: [number, number];
  depthStrength?: number;
  lighting?: "natural" | "soft" | "dramatic" | "documentary";
  time_of_day?: "day" | "dusk" | "night" | "dawn" | "unspecified";
  shot?: "auto" | "wide" | "medium" | "close" | "detail";
  memeText?: string;
  still?: boolean;
  overlay?: string;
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
  captionMode?: CaptionMode | "auto";
};

export const Narrated: React.FC<NarrationProps> = ({
  words, voice, scenes = [], audioFile = "narration.wav", niche = "rankings",
  format = "9:16", headline, brand = "RankRush", captionMode: globalCaption = "auto",
}) => {
  const [fontHandle] = React.useState(() => delayRender("Loading bundled fonts"));
  React.useEffect(() => {
    Promise.all([document.fonts.load('700 48px "Inter Variable"'), document.fonts.load('700 48px "Oswald Variable"'), document.fonts.load('700 48px "Libre Baskerville Variable"')]).then(() => continueRender(fontHandle), () => continueRender(fontHandle));
  }, [fontHandle]);
  const frame = useCurrentFrame();
  const {fps, durationInFrames, width, height} = useVideoConfig();
  const seconds = frame / fps;
  const style = styles[niche];
  const wide = format === "16:9";
  const documentary = niche === "terror_misterios";
  const activeScene = scenes.find((scene, i) => seconds >= scene.start && (i === scenes.length-1 || seconds < scenes[i+1].start));
  const captionMode = globalCaption !== "auto" ? globalCaption : activeScene?.caption ?? (documentary ? "off" : "highlight");
  const showCaptions = captionMode !== "off" && captionMode !== "selective";
  const ranking = niche === "rankings";
  const active = words.findIndex(word => seconds >= word.start && seconds < word.end);
  const last = words.reduce((index, word, i) => word.start <= seconds ? i : index, -1);
  const groups: {start: number; end: number}[] = [];
  let start = 0;
  for (let index = 0; showCaptions && index < words.length; index++) {
    const word = words[index];
    const length = words.slice(start, index + 1).map(item => item.text).join(" ").length;
    if (index > start && (length > (wide ? 40 : 26) || index - start >= (wide ? 6 : 4) ||
        /[.!?]$/.test(words[index - 1].text) ||
        word.start - words[index - 1].end > 0.55)) {
      groups.push({start, end: index});
      start = index;
    }
  }
  if (showCaptions && words.length > start) groups.push({start, end: words.length});
  const current = groups.find(group => last >= group.start && last < group.end);
  const group = current ? words.slice(current.start, current.end) : [];
  const captionEntrance = current ? Math.min(1,Math.max(0,(seconds-words[current.start].start)*8)) : 0;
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
        const motion = scene.camera ?? "push";
        const linear = Math.min(1, local/(end-from));
        const progress = linear*linear*(3-2*linear);
        const position = scene.focalPoint ? `${Math.min(.85,Math.max(.15,scene.focalPoint[0]))*100}% ${Math.min(.85,Math.max(.15,scene.focalPoint[1]))*100}%` : "50% 50%";
        const framing = scene.shot === "close" ? 1.1 : scene.shot === "detail" ? 1.17 : 1;
        const zoom = framing * (scene.still || motion === "still" ? 1 : motion === "pull" ? 1+style.zoom*(1-progress) : motion === "pan" ? 1.12 : motion === "depth" ? 1.13+progress*.05 : 1+style.zoom*progress);
        const move = motion === "pan" && !scene.still ? (progress-.5)*width*.04 : motion === "depth" && !scene.still ? (progress-.5)*width*(scene.depthStrength ?? .02) : 0;
        const baseFilter = documentary ? "saturate(.48) sepia(.23) brightness(.79) contrast(.94) blur(.38px)" : niche === "luxo" ? "saturate(.8) contrast(1.1) sepia(.08)" : niche === "historia" ? "saturate(.77) sepia(.12)" : "contrast(1.02) saturate(1.04)";
        const contextualGrade = scene.time_of_day === "night" ? "saturate(.88) brightness(.96)" : scene.time_of_day === "dusk" || scene.time_of_day === "dawn" ? "sepia(.07) saturate(.94)" : "";
        const filter = `${baseFilter} ${contextualGrade}`.trim();
        const transition = scene.transition ?? (documentary ? "cut" : "fade");
        const entrance = interpolate(local, [0, 10], [0, 1], {extrapolateRight: "clamp"});
        const rank = scene.rank === undefined ? scenes.length - index : scene.rank;
        const intro = rank === null || (index === 0 && seconds < (firstSentence?.end ?? 0));
        const title = intro ? headline || words.slice(1, 3).map(w => w.text).join(" ") : scene.label;
        return (
          <Sequence key={index} from={from} durationInFrames={end - from}>
            <AbsoluteFill style={{background: scene.kind === "black" ? "#000" : style.shade, overflow: "hidden"}}>
              {scene.kind === "video" && scene.file && (
                <Video src={staticFile(scene.file)} muted loop style={{width: "100%", height: "100%", objectFit: "cover", objectPosition:position, transformOrigin:position, filter, transform: `scale(${zoom}) translateX(${move}px)`}} />
              )}
              {scene.kind === "image" && scene.file && (
                <Img src={staticFile(scene.file)} style={{width: "100%", height: "100%", objectFit: "cover", objectPosition:position, transformOrigin:position, filter, transform: `scale(${zoom}) translateX(${move}px)`}} />
              )}
              {scene.kind === "image" && scene.foregroundFile && <Img src={staticFile(scene.foregroundFile)} style={{position:"absolute", inset:0, width:"100%", height:"100%", objectFit:"cover", objectPosition:position, transformOrigin:position, filter, transform:`scale(${zoom+progress*(scene.depthStrength ?? .025)}) translateX(${-move*.6}px)`}} />}
              {scene.kind === "map" && scene.mapCountry && <CountryMap country={scene.mapCountry} accent={style.accent} shade={style.shade} route={scene.route} point={scene.mapPoint} label={scene.mapLabel} />}
              {scene.kind === "fallback" && (
                <AbsoluteFill style={{background: `linear-gradient(160deg, ${style.shade}, #101827)`, alignItems: "center", justifyContent: "center"}}>
                  <div style={{fontSize: wide ? 90 : 80, fontWeight: 800, textAlign: "center", padding: margin}}>{documentary ? "" : scene.label}</div>
                </AbsoluteFill>
              )}
              {!documentary && <AbsoluteFill style={{background: "linear-gradient(180deg, rgba(0,0,0,.66) 0%, rgba(0,0,0,.10) 25%, transparent 45%, rgba(0,0,0,.45) 78%, rgba(0,0,0,.17) 100%)"}} />}
              {documentary && scene.kind !== "black" && <>
                <AbsoluteFill style={{background: "radial-gradient(ellipse at center, transparent 40%, rgba(0,0,0,.52) 100%)"}} />
                <svg width="100%" height="100%" style={{position:"absolute", inset:0, opacity:.075, mixBlendMode:"soft-light"}}><filter id={`grain-${index}`}><feTurbulence type="fractalNoise" baseFrequency=".82" numOctaves={3} seed={Math.floor(local / 3) % 50}/></filter><rect width="100%" height="100%" filter={`url(#grain-${index})`}/></svg>
              </>}
              {scene.overlay && <AbsoluteFill style={{alignItems:"center", justifyContent:"center", padding:margin, textAlign:"center", fontSize:wide ? 58 : 48, color:style.accent, textShadow:"0 2px 8px black", opacity:entrance}}>{scene.overlay}</AbsoluteFill>}
              {index > 0 && transition !== "cut" && local < 9 && <AbsoluteFill style={{backgroundColor:transition === "flash" ? "#fff" : style.shade, opacity:transition === "wipe" ? 1 : interpolate(local,[0,9],[transition === "flash" ? .45 : .8,0]), transform:transition === "wipe" ? `translateX(${local/9*100}%)` : undefined}} />}
              {scene.kind !== "black" && scene.lighting && scene.lighting !== "natural" && <AbsoluteFill style={{pointerEvents:"none", background:scene.lighting === "soft" ? "radial-gradient(ellipse at 30% 20%,rgba(255,230,200,.15),transparent 60%)" : scene.lighting === "dramatic" ? "linear-gradient(120deg,rgba(0,0,0,.23),transparent 55%,rgba(0,0,0,.30))" : "radial-gradient(ellipse at center,transparent 45%,rgba(0,0,0,.24))"}}/>}
              {scene.memeText && <div style={{position:"absolute",left:margin,right:margin,top:height*.42,textAlign:"center",fontSize:wide ? 62 : 58,fontWeight:800,overflowWrap:"anywhere",textShadow:"0 3px 6px #000,0 0 22px #000",opacity:entrance,color:"white"}}>{scene.memeText}</div>}
              {scene.graphic && <EditorialGraphic graphic={scene.graphic} accent={style.accent} shade={style.shade} />}
              {!documentary && <div style={{position: "absolute", top, left: margin, right: margin, display: "flex",
                alignItems: "center", justifyContent: ranking ? "space-between" : "flex-start", gap: 26,
                opacity: entrance, transform: `translateY(${(1 - entrance) * -24}px)`}}>
                {ranking && <div style={{fontSize: wide ? 96 : 110, lineHeight: 1, fontWeight: 700,
                    color: style.accent, letterSpacing: -5, textShadow: "0 2px 10px #000"}}>
                  {intro ? ranks : "#" + rank}
                </div>}
                {ranking && local < 20 && index > 0 && <div style={{position: "absolute", left: -15, top: -5, pointerEvents: "none"}}><Pulse size={115} /></div>}
                {!ranking && <div style={{width: 9, height: wide ? 70 : 84, borderRadius: 4, backgroundColor: style.accent}} />}
                <div style={{flex: 1, fontSize: wide ? 57 : 54, lineHeight: 1.04, fontWeight: style.weight,
                    textAlign: ranking ? "right" : "left", textTransform: niche === "historia" || niche === "historias_biblicas" ? "none" : "uppercase",
                    overflowWrap: "anywhere", textShadow: "0 3px 12px #000"}}>
                  {title}
                </div>
              </div>}
              {ranking && <div style={{position: "absolute", top: wide ? 710 : 1138, left: margin, right: margin, height: 5, display: "flex", gap: 8}}>
                {Array.from({length: ranks}, (_, slot) => <div key={slot} style={{flex: 1, borderRadius: 3, background: slot < ranks - (rank ?? ranks) + 1 ? style.accent : "rgba(255,255,255,.25)"}} />)}
              </div>}
            </AbsoluteFill>
          </Sequence>
        );
      })}
      {!documentary && (scenes.length > 0 && brand ? (
        <div style={{position: "absolute", top: wide ? 52 : 95, left: margin, fontSize: wide ? 34 : 42,
            fontWeight: 900, color: style.accent, textShadow: "0 2px 8px #000"}}>{brand}</div>
      ) : scenes.length === 0 && (
        <div style={{position: "absolute", top: 180, left: margin, fontSize: 65, fontWeight: 900}}>{brand || "Voice test"} · {voice}</div>
      ))}
      {showCaptions && visible && current && (
        <div style={{
          position: "absolute", left: wide ? width * 0.14 : 140, right: wide ? width * 0.14 : 140,
          top: wide ? height * (activeScene?.graphic ? .78 : .69) : activeScene?.graphic ? 1450 : 1190, height: wide ? 170 : 220,
          display: "flex", alignItems: "center", justifyContent: "center", boxSizing: "border-box", padding: 16,
        }}>
          <div style={{display: "flex", flexWrap: "wrap", justifyContent: "center", alignItems: "baseline",
            gap: "6px 18px", opacity: captionMode === "animated" ? .65+.35*captionEntrance : 1,
            transform: captionMode === "animated" ? `translateY(${(1-captionEntrance)*10}px)` : undefined, width: "100%", minWidth: 0, fontFamily: "Inter Variable, Arial, sans-serif",
            fontSize: group.some(word=> word.text.length>18) ? 42 : wide ? 64 : 72, lineHeight: 1.12, fontWeight: 800, textAlign: "center",
            textShadow: "0 2px 6px #000, 0 0 12px #000, 0 3px 14px #000"}}>
            {group.map((word, index) => (
              <span key={current.start + index} style={{display: "block", maxWidth: "100%", minWidth: 0,
                overflowWrap: "anywhere", color: captionMode === "highlight" && active === current.start + index ? style.accent : "#fff"}}>{word.text}</span>
            ))}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
