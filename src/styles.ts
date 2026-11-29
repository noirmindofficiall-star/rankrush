export const styles = {
  rankings: {accent: "#FFDA42", font: "Oswald Variable, Arial, sans-serif", shade: "#07101E", zoom: 0.09, weight: 700},
  curiosidades: {accent: "#45E7E0", font: "Inter Variable, Arial, sans-serif", shade: "#061A20", zoom: 0.08, weight: 800},
  geografia: {accent: "#72E6AD", font: "Inter Variable, Arial, sans-serif", shade: "#09251D", zoom: 0.05, weight: 800},
  historia: {accent: "#F3CD97", font: "Libre Baskerville Variable, Georgia, serif", shade: "#241B16", zoom: 0.04, weight: 700},
  psicologia: {accent: "#C4A7FF", font: "Inter Variable, Arial, sans-serif", shade: "#17102B", zoom: 0.035, weight: 700},
  noticias: {accent: "#FF5A58", font: "Oswald Variable, Arial, sans-serif", shade: "#111C31", zoom: 0.02, weight: 900},
  motivacao: {accent: "#FFB85C", font: "Libre Baskerville Variable, Georgia, serif", shade: "#24190C", zoom: 0.05, weight: 700},
  terror_misterios: {accent: "#D2C5A3", font: "Libre Baskerville Variable, Georgia, serif", shade: "#11140F", zoom: 0.085, weight: 700},
  tecnologia: {accent: "#57CEFF", font: "Inter Variable, Arial, sans-serif", shade: "#061C32", zoom: 0.055, weight: 800},
  historias_biblicas: {accent: "#E9BC73", font: "Libre Baskerville Variable, Georgia, serif", shade: "#2C2116", zoom: 0.035, weight: 700},
  luxo: {accent: "#D6B76B", font: "Libre Baskerville Variable, Georgia, serif", shade: "#151416", zoom: 0.045, weight: 700},
  ciencia: {accent: "#8DE5FF", font: "Inter Variable, Arial, sans-serif", shade: "#10233C", zoom: 0.035, weight: 700},
  futebol: {accent: "#B8FD53", font: "Oswald Variable, Arial, sans-serif", shade: "#0D2020", zoom: 0.07, weight: 800},
  viagens: {accent: "#8EE9E1", font: "Inter Variable, Arial, sans-serif", shade: "#08262C", zoom: 0.065, weight: 800},
} as const;

export type Niche = keyof typeof styles;
